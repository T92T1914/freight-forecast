"""Print the tables of docs/horizon-evaluation.md from the saved results.

The report copies these tables as they print, and a test checks that it does.
"""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "docs/horizon-results.json"
REVISED = ROOT / "docs/interval-results.json"
NAMES = {
    "monthly_refit_ridge": "Monthly refit Ridge",
    "last_observation": "Last observation",
    "seasonal_naive": "Same month last year",
}
POINT_KEY = {
    "monthly_refit_ridge": "model",
    "last_observation": "last_observation",
    "seasonal_naive": "seasonal_naive",
}
OUTCOMES = {"first_release": "first release", "latest_available": "latest value"}


def _p(value: float) -> str:
    return "below 0.001" if value < 0.0005 else f"{value:.3f}"


def point_table(results: dict) -> str:
    lines = [
        "| Horizon | Forecaster | MAE, first release | MAE, latest value |",
        "|---|---|---:|---:|",
    ]
    for horizon, forecasters in results["point"].items():
        for name, cell in forecasters.items():
            lines.append(
                f"| {horizon[-1]} | {NAMES[name]} | "
                f"{cell['first_release']['mae']:.3f} | "
                f"{cell['latest_available']['mae']:.3f} |"
            )
    return "\n".join(lines)


def range_table(results: dict, horizon: str) -> str:
    lines = [
        "| Forecaster | Method | Outcome | Covered of 72 | Wilson 95% range "
        "| Mean width | Mean interval score | Kupiec p |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for name, methods in results["ranges"][horizon].items():
        for method, outcomes in methods.items():
            for outcome, cell in outcomes.items():
                s = cell["overall"]
                width = (
                    "infinite" if s["mean_width"] is None else f"{s['mean_width']:.2f}"
                )
                score = (
                    "infinite"
                    if s["mean_interval_score"] is None
                    else f"{s['mean_interval_score']:.2f}"
                )
                lines.append(
                    f"| {NAMES[name]} | {method} | {OUTCOMES[outcome]} | "
                    f"{s['covered']} | {s['wilson_low'] * 100:.1f} to "
                    f"{s['wilson_high'] * 100:.1f} percent | {width} | {score} | "
                    f"{_p(cell['tests']['kupiec_all']['p_value'])} |"
                )
    return "\n".join(lines)


def _christoffersen(test: dict) -> tuple[str, str]:
    if test["status"] != "defined":
        return "undefined", "undefined"
    return (
        _p(test["independence_p_value"]),
        _p(test["conditional_p_value"]),
    )


def one_step_tests_table(results: dict) -> str:
    lines = [
        "| Forecaster | Method | Outcome | Independence p | Conditional coverage p |",
        "|---|---|---|---:|---:|",
    ]
    for name, methods in results["ranges"]["horizon_1"].items():
        for method, outcomes in methods.items():
            for outcome, cell in outcomes.items():
                independence, conditional = _christoffersen(
                    cell["tests"]["christoffersen_all"]
                )
                lines.append(
                    f"| {NAMES[name]} | {method} | {OUTCOMES[outcome]} | "
                    f"{independence} | {conditional} |"
                )
    return "\n".join(lines)


def three_step_tests_table(results: dict) -> str:
    lines = [
        "| Forecaster | Method | Outcome | Offset 0 Kupiec p | Offset 1 Kupiec p "
        "| Offset 2 Kupiec p | Independence p, offsets 0 1 2 |",
        "|---|---|---|---:|---:|---:|---|",
    ]
    for name, methods in results["ranges"]["horizon_3"].items():
        for method, outcomes in methods.items():
            for outcome, cell in outcomes.items():
                offsets = cell["tests"]["offsets"]
                kupiec = [_p(offsets[k]["kupiec"]["p_value"]) for k in "012"]
                independence = " ".join(
                    _christoffersen(offsets[k]["christoffersen"])[0] for k in "012"
                )
                lines.append(
                    f"| {NAMES[name]} | {method} | {OUTCOMES[outcome]} | "
                    f"{kupiec[0]} | {kupiec[1]} | {kupiec[2]} | {independence} |"
                )
    return "\n".join(lines)


def revised_table(revised: dict) -> str:
    lines = [
        "| Forecaster | Method | Covered of 72 | Mean width | Mean interval score |",
        "|---|---|---:|---:|---:|",
    ]
    for group in revised["groups"]:
        s = group["summary"]
        name = NAMES[
            "monthly_refit_ridge"
            if group["point_method"] == "model"
            else group["point_method"]
        ]
        lines.append(
            f"| {name} | {group['interval_method']} | {s['covered']} | "
            f"{s['mean_width']:.2f} | {s['mean_interval_score']:.2f} |"
        )
    return "\n".join(lines)


def render(results: dict, revised: dict) -> dict[str, str]:
    return {
        "point": point_table(results),
        "range_1": range_table(results, "horizon_1"),
        "range_3": range_table(results, "horizon_3"),
        "tests_1": one_step_tests_table(results),
        "tests_3": three_step_tests_table(results),
        "revised": revised_table(revised),
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=RESULTS)
    parser.add_argument("--revised", type=Path, default=REVISED)
    args = parser.parse_args(argv)
    tables = render(
        json.loads(args.results.read_text(encoding="utf-8")),
        json.loads(args.revised.read_text(encoding="utf-8")),
    )
    for name, text in tables.items():
        print(f"## {name}\n\n{text}\n")


if __name__ == "__main__":
    main()
