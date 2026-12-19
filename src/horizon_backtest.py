"""Replay the one and three step forecasts and three range methods on first releases.

The protocol is docs/horizon-protocol.json. The estimator, its features, the ledger
policies and the three range methods are the existing ones. A miss calibrates a
range only once its target's first release was published at the origin. Nothing is
tuned.
"""

import argparse
import hashlib
import json
from dataclasses import dataclass
from fractions import Fraction
from math import erfc, exp, log, sqrt
from pathlib import Path

import numpy as np
import pandas as pd

from src.intervals import radius
from src.real_time_backtest import forecast_origin
from src.vintages import MANIFEST, TABLE, first_vintage, load_vintages, lookahead_rows

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "docs/horizon-protocol.json"
OUTCOMES = ("first_release", "latest_available")
METHODS = ("fixed", "rolling", "adaptive")
FORECASTERS = {
    1: ("monthly_refit_ridge", "last_observation", "seasonal_naive"),
    3: ("last_observation", "seasonal_naive"),
}
WARM_UP_START = pd.Timestamp("2014-09-01")
TARGET = Fraction("0.1")
STEP = Fraction("0.005")
WINDOW = 60
Z = 1.959964


@dataclass(frozen=True)
class Record:
    """One forecast issued at its own origin, with the outcomes it is scored on."""

    month: str
    origin_vintage: str
    first_release_vintage: str
    forecast: float
    first_release: float
    latest_available: float


def _month(value: pd.Timestamp) -> str:
    return f"{value:%Y-%m}"


def point_forecast(
    table: pd.DataFrame, target: pd.Timestamp, horizon: int, name: str
) -> tuple[pd.Timestamp, float]:
    """One forecast from the vintage that first held the month `horizon` before."""
    last = target - pd.DateOffset(months=horizon)
    origin = first_vintage(table, last)
    if name == "monthly_refit_ridge":
        if horizon != 1:
            raise ValueError("the Ridge refit exists at one step only")
        return origin, forecast_origin(table, target)["model"]
    snapshot = table.loc[
        (table["vintage_date"] == origin) & (table["obs_date"] <= last)
    ].sort_values("obs_date")
    if not lookahead_rows(snapshot, last + pd.DateOffset(months=1), origin).empty:
        raise ValueError(f"origin for {target:%Y-%m} reads a later value")
    values = snapshot.set_index("obs_date")["value"]
    if name == "last_observation":
        return origin, float(values.loc[last])
    if name == "seasonal_naive":
        return origin, float(values.loc[target - pd.DateOffset(months=12)])
    raise ValueError(f"unknown forecaster {name}")


def build_records(
    table: pd.DataFrame, horizon: int, name: str, last_target: pd.Timestamp
) -> list[Record]:
    latest = table.loc[table["vintage_date"] == table["vintage_date"].max()]
    latest = latest.set_index("obs_date")["value"]
    records = []
    for target in pd.date_range(WARM_UP_START, last_target, freq="MS"):
        origin, forecast = point_forecast(table, target, horizon, name)
        first = first_vintage(table, target)
        released = table.loc[
            (table["vintage_date"] == first) & (table["obs_date"] == target), "value"
        ]
        records.append(
            Record(
                _month(target),
                f"{origin:%Y-%m-%d}",
                f"{first:%Y-%m-%d}",
                forecast,
                float(released.iloc[0]),
                float(latest.loc[target]),
            )
        )
    return records


def published_by_origin(candidate: Record, current: Record) -> bool:
    """A miss is known only for an earlier target released on or before the origin."""
    return (
        candidate.month < current.month
        and candidate.first_release_vintage <= current.origin_vintage
    )


def ignores_publication(candidate: Record, current: Record) -> bool:
    """Wrong on purpose: every earlier target counts, published or not."""
    return candidate.month < current.month


def miss(record: Record) -> float:
    return abs(record.forecast - record.first_release)


def replay_ranges(
    records: list[Record],
    method: str,
    first_scored: str,
    known=published_by_origin,
) -> list[dict]:
    """Issue one range per scored target using only the misses known at its origin."""
    if method not in METHODS:
        raise ValueError("unsupported range method")
    rows, outcomes_missed, frozen = [], {}, None
    for index, record in enumerate(records):
        if record.month < first_scored:
            continue
        usable = [r for r in records[:index] if known(r, record)]
        if len(usable) < WINDOW:
            raise ValueError(f"fewer than {WINDOW} misses known for {record.month}")
        window = usable[-WINDOW:]
        if method == "fixed":
            frozen = frozen or window
            window = frozen
        alpha, fed = TARGET, []
        if method == "adaptive":
            fed = [r for r in usable if r.month in outcomes_missed]
            alpha = TARGET + STEP * sum(TARGET - outcomes_missed[r.month] for r in fed)
        half, rank = radius([miss(r) for r in window], alpha)
        point = record.forecast
        lower = None if half is None else point - half
        upper = None if half is None else point + half
        row = {
            "month": record.month,
            "origin_vintage": record.origin_vintage,
            "point": point,
            "lower": lower,
            "upper": upper,
            "status": "unbounded" if half is None else "finite",
            "alpha": float(alpha),
            "rank": rank,
            "calibration_first": window[0].month,
            "calibration_last": window[-1].month,
            "calibration_months": [r.month for r in window],
            "adaptive_months": [r.month for r in fed],
            "outcomes": {},
        }
        for outcome in OUTCOMES:
            row["outcomes"][outcome] = _score(row, getattr(record, outcome))
        outcomes_missed[record.month] = int(
            not row["outcomes"]["first_release"]["covered"]
        )
        rows.append(row)
    return rows


def _score(row: dict, actual: float) -> dict:
    if row["status"] == "unbounded":
        return {"actual": actual, "covered": True, "width": None, "score": None}
    width = row["upper"] - row["lower"]
    outside = max(row["lower"] - actual, 0) + max(actual - row["upper"], 0)
    covered = row["lower"] <= actual <= row["upper"]
    score = width if covered else width + 2 / float(TARGET) * outside
    return {"actual": actual, "covered": covered, "width": width, "score": score}


def check_no_leak(rows: list[dict], records: list[Record]) -> None:
    """Fail if a range or the adaptive level used a miss not published at its origin."""
    by_month = {record.month: record for record in records}
    for row in rows:
        for label, months in (
            ("calibration", row["calibration_months"]),
            ("adaptive update", row["adaptive_months"]),
        ):
            for month in months:
                used = by_month[month]
                if month >= row["month"]:
                    raise ValueError(f"{label} for {row['month']} uses {month}")
                if used.first_release_vintage > row["origin_vintage"]:
                    raise ValueError(
                        f"{label} for {row['month']} uses {month}, first released "
                        f"{used.first_release_vintage} after the origin "
                        f"{row['origin_vintage']}"
                    )


def wilson(covered: int, count: int) -> tuple[float, float]:
    share = covered / count
    scale = 1 + Z**2 / count
    centre = (share + Z**2 / (2 * count)) / scale
    half = Z * sqrt(share * (1 - share) / count + Z**2 / (4 * count**2)) / scale
    return centre - half, centre + half


def _ll(count: int, probability: float) -> float:
    return count * log(probability) if count else 0.0


def kupiec(count: int, misses: int, miss_probability: float = 0.1) -> dict:
    """Unconditional coverage likelihood ratio, one degree of freedom."""
    share = misses / count
    statistic = -2 * (
        _ll(count - misses, 1 - miss_probability)
        + _ll(misses, miss_probability)
        - _ll(count - misses, 1 - share)
        - _ll(misses, share)
    )
    statistic = max(statistic, 0.0)
    return {
        "status": "defined",
        "origins": count,
        "misses": misses,
        "statistic": statistic,
        "p_value": erfc(sqrt(statistic / 2)),
    }


def christoffersen(misses: list[int], miss_probability: float = 0.1) -> dict:
    """Independence and conditional coverage tests on a miss sequence."""
    pairs = list(zip(misses, misses[1:], strict=False))
    n00, n01, n10, n11 = (
        sum(1 for pair in pairs if pair == (a, b)) for a in (0, 1) for b in (0, 1)
    )
    if n00 + n01 == 0 or n10 + n11 == 0:
        return {"status": "undefined", "transitions": [n00, n01, n10, n11]}
    pooled = (n01 + n11) / len(pairs)
    after_hit, after_miss = n01 / (n00 + n01), n11 / (n10 + n11)
    independence = max(
        -2
        * (
            _ll(n00 + n10, 1 - pooled)
            + _ll(n01 + n11, pooled)
            - _ll(n00, 1 - after_hit)
            - _ll(n01, after_hit)
            - _ll(n10, 1 - after_miss)
            - _ll(n11, after_miss)
        ),
        0.0,
    )
    conditional = kupiec(len(misses), sum(misses), miss_probability)["statistic"]
    conditional += independence
    return {
        "status": "defined",
        "transitions": [n00, n01, n10, n11],
        "independence_statistic": independence,
        "independence_p_value": erfc(sqrt(independence / 2)),
        "conditional_statistic": conditional,
        "conditional_p_value": exp(-conditional / 2),
    }


def _summary(rows: list[dict], outcome: str) -> dict:
    cells = [row["outcomes"][outcome] for row in rows]
    covered = sum(cell["covered"] for cell in cells)
    unbounded = sum(row["status"] == "unbounded" for row in rows)
    finite = [cell for cell in cells if cell["width"] is not None]
    low, high = wilson(covered, len(cells))
    return {
        "origins": len(cells),
        "covered": covered,
        "coverage": covered / len(cells),
        "wilson_low": low,
        "wilson_high": high,
        "unbounded": unbounded,
        "mean_width": None
        if unbounded
        else float(np.mean([c["width"] for c in cells])),
        "mean_interval_score": None
        if unbounded
        else float(np.mean([c["score"] for c in cells])),
        "finite_only_origins": len(finite),
        "finite_only_mean_width": float(np.mean([c["width"] for c in finite]))
        if finite
        else None,
        "finite_only_mean_interval_score": float(np.mean([c["score"] for c in finite]))
        if finite
        else None,
    }


def _tests(rows: list[dict], outcome: str, horizon: int) -> dict:
    sequence = [int(not row["outcomes"][outcome]["covered"]) for row in rows]
    result = {"kupiec_all": kupiec(len(sequence), sum(sequence))}
    if horizon == 1:
        result["christoffersen_all"] = christoffersen(sequence)
        return result
    result["offsets"] = {}
    for offset in range(3):
        part = sequence[offset::3]
        result["offsets"][str(offset)] = {
            "first_target": rows[offset]["month"],
            "origins": len(part),
            "kupiec": kupiec(len(part), sum(part)),
            "christoffersen": christoffersen(part),
        }
    return result


def _point(records: list[Record], first_scored: str) -> dict:
    scored = [r for r in records if r.month >= first_scored]
    result = {}
    for outcome in OUTCOMES:
        errors = [abs(r.forecast - getattr(r, outcome)) for r in scored]
        years = sorted({r.month[:4] for r in scored})
        result[outcome] = {
            "mae": float(np.mean(errors)),
            "by_year": {
                year: float(
                    np.mean(
                        [
                            abs(r.forecast - getattr(r, outcome))
                            for r in scored
                            if r.month.startswith(year)
                        ]
                    )
                )
                for year in years
            },
        }
    return result


def evaluate(table: pd.DataFrame, protocol: dict) -> dict:
    first_scored = protocol["origins"]["first_target"]
    last_target = pd.Timestamp(protocol["origins"]["last_target"] + "-01")
    point, ranges, rows_out, forecasts = {}, {}, {}, {}
    for horizon, names in FORECASTERS.items():
        key = f"horizon_{horizon}"
        point[key], ranges[key], rows_out[key], forecasts[key] = {}, {}, {}, {}
        for name in names:
            records = build_records(table, horizon, name, last_target)
            point[key][name] = _point(records, first_scored)
            forecasts[key][name] = [
                record.__dict__ for record in records if record.month >= first_scored
            ]
            ranges[key][name], rows_out[key][name] = {}, {}
            for method in METHODS:
                rows = replay_ranges(records, method, first_scored)
                check_no_leak(rows, records)
                ranges[key][name][method] = {}
                for outcome in OUTCOMES:
                    years = sorted({row["month"][:4] for row in rows})
                    ranges[key][name][method][outcome] = {
                        "overall": _summary(rows, outcome),
                        "by_year": {
                            year: _summary(
                                [r for r in rows if r["month"].startswith(year)],
                                outcome,
                            )
                            for year in years
                        },
                        "tests": _tests(rows, outcome, horizon),
                    }
                rows_out[key][name][method] = [
                    {
                        k: v
                        for k, v in row.items()
                        if k not in ("calibration_months", "adaptive_months")
                    }
                    for row in rows
                ]
    return {
        "schema_version": 1,
        "evaluation_kind": "real_time_horizon_first_release_calibration",
        "protocol_id": protocol["id"],
        "units": "index_points_2000_average_100",
        "months": 72,
        "warm_up_first_target": f"{WARM_UP_START:%Y-%m}",
        "latest_vintage": f"{table['vintage_date'].max():%Y-%m-%d}",
        "point": point,
        "ranges": ranges,
        "forecasts": forecasts,
        "intervals": rows_out,
        "limitations": protocol["limits"],
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--table", type=Path, default=TABLE)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--protocol", type=Path, default=PROTOCOL)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    table = load_vintages(args.table, args.manifest)
    protocol_raw = args.protocol.read_bytes()
    report = evaluate(table, json.loads(protocol_raw))
    report["provenance"] = {
        "vintage_manifest": json.loads(args.manifest.read_bytes()),
        "protocol_sha256": hashlib.sha256(
            protocol_raw.replace(b"\r\n", b"\n")
        ).hexdigest(),
        "protocol_hash_line_endings": "LF",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(f"Saved horizon evaluation to {args.output}")


if __name__ == "__main__":
    main()
