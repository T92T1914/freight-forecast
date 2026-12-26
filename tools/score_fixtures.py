"""Write the synthetic scoring fixtures into a new folder, without the network.

Every page, record and declaration here is invented. Three index values are real:
September 2026 at 135.8, its later revision to 138.1 and October 2026 at 136.4.
"""

import argparse
import hashlib
import io
import json
import sys
from contextlib import suppress
from datetime import date, datetime
from email.message import Message
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.bts_release import (  # noqa: E402
    MONTHS,
    capture_release,
    capture_schedule,
    correction_wording,
)
from src.ledger import SERIES, UNITS, _month, _shift_month  # noqa: E402
from src.provenance import digest  # noqa: E402

SCHEDULE_URL = (
    "https://www.bts.gov/newsroom/transportation-services-index-2026-release-schedule"
)
PLANNED = {"2026-08": "2026-10-14", "2026-09": "2026-11-12", "2026-10": "2026-12-09"}
ON_TIME = "2026-11-13T15:00:00+00:00"
AFTER_NEXT = "2026-12-10T15:00:00+00:00"
ISSUED = "2026-08-17T12:00:00+00:00"
REVISIONS = (
    "<p>This invented paragraph stands in for the one in which a bulletin describes "
    "the months before its own, and it says nothing about the page itself. "
    "Revisions: Earlier months in this invented release changed because the "
    "synthetic seasonal factors were estimated again.</p>"
)
UNIT_TEXT = (
    b"SYNTHETIC FIXTURE. Invented unit statement: seasonally adjusted, 2000 = 100.\n"
)


class _Response(io.BytesIO):
    """An invented HTTP response, so a fixture passes the real capture checks."""

    status = 200

    def __init__(self, url, raw):
        super().__init__(raw)
        self.url = url
        self.headers = Message()
        self.headers["Content-Type"] = "text/html; charset=utf-8"

    def geturl(self):
        return self.url


def _name(month):
    return f"{MONTHS[int(month[5:]) - 1]} {month[:4]}"


def _long_date(day):
    value = date.fromisoformat(day)
    return f"{value:%A}, {MONTHS[value.month - 1]} {value.day}, {value.year}"


def release_url(month):
    return (
        f"https://www.bts.gov/newsroom/{_name(month).lower().replace(' ', '-')}"
        "-freight-transportation-services-index-tsi-synthetic-fixture"
    )


def release_page(month, displayed, values):
    """A reduced bulletin with the fields the parser reads."""
    rows = "\n".join(
        f"<tr><td>{MONTHS[int(name[5:]) - 1][:3]}-{name[2:4]}</td><td>{value}</td></tr>"
        for name, value in values
    )
    return f"""<!doctype html>
<!-- SYNTHETIC FIXTURE. Not an official release and not publication proof. -->
<html lang="en"><head><meta charset="utf-8"><title>Synthetic release</title></head>
<body>
<h1>{_name(month)} Freight Transportation Services Index (TSI)</h1>
<div>{_long_date(displayed)}</div>
<p>BTS {displayed[2:4]}-{int(displayed[5:7])}</p>
<table><tr><th>Month</th><th>Freight TSI</th></tr>
{rows}
</table>
{REVISIONS}
</body></html>
""".encode()


def schedule_page(planned):
    rows = "\n".join(
        f"<tr><td>{_name(month)}</td><td>{_long_date(day)}</td><td>9:00 AM</td></tr>"
        for month, day in planned.items()
    )
    return f"""<!doctype html>
<!-- SYNTHETIC FIXTURE. Not an official schedule. -->
<html lang="en"><head><meta charset="utf-8"><title>Synthetic schedule</title></head>
<body>
<h1>Transportation Services Index 2026 Release Schedule</h1>
<table><tr><th>Data Period</th><th>Release Date</th><th>Time</th></tr>
{rows}
</table>
</body></html>
""".encode()


def record(target, issued, horizon=3):
    """The key and payload of one invented issuance."""
    available = _shift_month(target, -horizon)
    family, schema = {
        1: ("last_observation", "bts-last-observation-v1"),
        3: ("last_observation_h3", "bts-last-observation-h3-v1"),
    }[horizon]
    policy = {
        "family": family,
        "series": SERIES,
        "units": UNITS,
        "horizon": horizon,
        "feature_schema": schema,
        "model_id": digest({"synthetic": family}),
    }
    elapsed = _month(target) <= datetime.fromisoformat(issued)
    return {
        "key": f"synthetic-{target}-{issued[:10]}",
        "payload": {
            "schema_version": 1,
            "evidence_kind": "synthetic_fixture",
            "classification": "elapsed_period_nowcast" if elapsed else "forecast",
            "series": SERIES,
            "units": UNITS,
            "target_month": target,
            "issued_at": issued,
            "issue_timezone": "UTC",
            "horizon": horizon,
            "prediction": 130.0,
            "last_observation": 130.0,
            "seasonal_naive": 125.0,
            "uncertainty": None,
            "source": {
                "url": "https://example.invalid/synthetic-fixture",
                "published_at": None,
                "retrieved_at": issued,
                "publication_verified": False,
                "publication_basis": "Invented values and clocks",
            },
            "vintage": {
                "sha256": digest({"synthetic_vintage": available}),
                "history_id": digest({"synthetic_history": available}),
                "kind": "synthetic_fixture",
                "available_through": available,
            },
            "artifact": {
                **policy,
                "policy": policy,
                "policy_id": digest(policy),
                "training_cutoff": available,
            },
        },
    }


def _new_file(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)


def write_json(path, value):
    _new_file(path, (json.dumps(value, indent=2, allow_nan=False) + "\n").encode())


def review(receipt, month, value, published, offset="-05:00"):
    """A declaration that rests on the retained release itself."""

    def evidence(role, basis):
        return {
            "file": "body.bin",
            "role": role,
            "sha256": receipt["sha256"],
            "url": receipt["resolved_url"],
            "basis": "Synthetic. " + basis,
        }

    return {
        "schema_version": 1,
        "evidence_scope": "synthetic_rehearsal",
        "source_sha256": receipt["sha256"],
        "source_url": receipt["resolved_url"],
        "target_month": month,
        "value": value,
        "publication": {
            **evidence(
                "actual_publication",
                "The page shows a date and no time, so 00:00 US Eastern is a lower "
                "bound and not the release time",
            ),
            "published_at": published,
            "display_date_offset": offset,
            "timezone_basis": "Synthetic. US Eastern on the displayed date",
        },
        "first_release": {
            **evidence(
                "original_unrevised_release",
                "The bulletin for the target month itself. The phrases below describe "
                "earlier months and do not say that this page was changed",
            ),
            "whole_page_read": True,
            "wording_read": correction_wording(f"{REVISIONS}</html>".encode()),
        },
        "unit_evidence": {
            "file": "units.txt",
            "role": "series_units",
            "sha256": hashlib.sha256(UNIT_TEXT).hexdigest(),
            "url": "https://example.invalid/synthetic-units",
            "basis": "Synthetic. Invented unit statement",
            "series": SERIES,
            "units": UNITS,
            "seasonally_adjusted": True,
        },
    }


def capture(output, month, raw, retrieved, review_of=None):
    """Run the real capture on an invented response, then add the declaration."""
    receipt = capture_release(
        release_url(month),
        output,
        clock=lambda: datetime.fromisoformat(retrieved),
        open_url=lambda request, timeout: _Response(request.full_url, raw),
    )
    if review_of:
        _new_file(output / "units.txt", UNIT_TEXT)
        write_json(output / "review.json", review(receipt, month, **review_of))
    return receipt


def capture_plan(output, planned, retrieved):
    return capture_schedule(
        SCHEDULE_URL,
        output,
        clock=lambda: datetime.fromisoformat(retrieved),
        open_url=lambda request, timeout: _Response(
            request.full_url, schedule_page(planned)
        ),
    )


FIRST = (("2026-08", 134.9), ("2026-09", 135.8))
REVISED = (("2026-08", 134.9), ("2026-09", 138.1), ("2026-10", 136.4))
LOWER_BOUND = {"value": 135.8, "published": "2026-11-12T00:00:00-05:00"}
SHARED_RECORD = "../score-release/2026-09-outlook.json"
SHARED_PLAN = {"schedule-2026": "../score-release/schedule-2026"}


def _fixture(output, name, now, records, captures, refused_by=None):
    spec = {
        "description": "Synthetic. " + name,
        "now": now,
        "target_month": "2026-09",
        "records": records,
        "captures": captures,
        "lost": ["2026-05", "2026-06"],
    }
    if refused_by:
        spec["refused_by"] = refused_by
    write_json(output / "fixture.json", spec)


def build(output):
    """Write every fixture. The folder has to be new, and nothing is replaced."""
    output.mkdir(parents=True)

    def folder(name):
        path = output / name
        path.mkdir()
        return path

    first_page = release_page("2026-09", PLANNED["2026-09"], FIRST)

    path = folder("score-release")
    issued = {
        "2026-08-outlook": ("2026-08", "2026-07-20T12:00:00+00:00"),
        "2026-09-outlook": ("2026-09", ISSUED),
        "2026-09-outlook-again": ("2026-09", "2026-08-18T12:00:00+00:00"),
        "2026-10-outlook": ("2026-10", "2026-09-21T12:00:00+00:00"),
    }
    for name, (target, instant) in issued.items():
        write_json(path / f"{name}.json", record(target, instant))
    capture(path / "release-2026-09", "2026-09", first_page, ON_TIME, LOWER_BOUND)
    capture_plan(path / "schedule-2026", PLANNED, ON_TIME)
    _fixture(
        path,
        "The release is captured the day after it appears",
        ON_TIME,
        {name: f"{name}.json" for name in issued},
        {"release-2026-09": "release-2026-09", "schedule-2026": "schedule-2026"},
    )

    path = folder("score-refused-revision")
    capture(
        path / "release-2026-10",
        "2026-10",
        release_page("2026-10", PLANNED["2026-10"], REVISED),
        AFTER_NEXT,
    )
    _fixture(
        path,
        "Only the October release is retained, and it shows September revised to 138.1",
        AFTER_NEXT,
        {"2026-09-outlook": SHARED_RECORD},
        {"release-2026-10": "release-2026-10", **SHARED_PLAN},
        "no-first-release",
    )

    late_plan = {"schedule-2026": "../score-refused-late-capture/schedule-2026"}
    path = folder("score-refused-late-capture")
    capture_plan(path / "schedule-2026", PLANNED, AFTER_NEXT)
    capture(path / "release-2026-09", "2026-09", first_page, AFTER_NEXT, LOWER_BOUND)
    _fixture(
        path,
        "The September release is captured after the October release",
        AFTER_NEXT,
        {"2026-09-outlook": SHARED_RECORD},
        {"release-2026-09": "release-2026-09", "schedule-2026": "schedule-2026"},
        "capture-outside-window",
    )

    path = folder("score-refused-early-capture")
    early = "2026-08-17T11:00:00+00:00"
    capture(path / "release-2026-09", "2026-09", first_page, early)
    _fixture(
        path,
        "The capture is an hour older than the record",
        ON_TIME,
        {"2026-09-outlook": SHARED_RECORD},
        {"release-2026-09": "release-2026-09", **SHARED_PLAN},
        "capture-before-issue",
    )

    path = folder("score-refused-missing-release")
    _fixture(
        path,
        "No release was captured before the window closed",
        AFTER_NEXT,
        {"2026-09-outlook": SHARED_RECORD},
        late_plan,
        "no-first-release",
    )

    path = folder("score-refused-corrected")
    notice = b"<p>Revised on November 13, 2026.</p>\n<table>"
    changed = release_page("2026-09", PLANNED["2026-09"], FIRST)
    changed = changed.replace(b"<table>", notice).replace(b"135.8", b"138.1")
    capture(
        path / "release-2026-09",
        "2026-09",
        changed,
        ON_TIME,
        {**LOWER_BOUND, "value": 138.1},
    )
    _fixture(
        path,
        "The page says that it was revised, and the declaration does not mention it",
        ON_TIME,
        {"2026-09-outlook": SHARED_RECORD},
        {"release-2026-09": "release-2026-09", **SHARED_PLAN},
        "corrected-release",
    )

    path = folder("score-refused-two-values")
    doubled = release_page("2026-09", PLANNED["2026-09"], (*FIRST, ("2026-09", 138.1)))
    with suppress(ValueError):
        capture(path / "release-2026-09", "2026-09", doubled, ON_TIME)
    _fixture(
        path,
        "The release holds two September values, so its capture failed",
        ON_TIME,
        {"2026-09-outlook": SHARED_RECORD},
        {"release-2026-09": "release-2026-09", **SHARED_PLAN},
        "no-first-release",
    )

    path = folder("score-refused-elapsed-target")
    write_json(
        path / "2026-09-nowcast.json",
        record("2026-09", "2026-10-20T12:00:00+00:00", horizon=1),
    )
    _fixture(
        path,
        "The record was issued after September ended",
        ON_TIME,
        {"2026-09-nowcast": "2026-09-nowcast.json"},
        {"release-2026-09": "../score-release/release-2026-09", **SHARED_PLAN},
        "target-ended-at-issue",
    )

    path = folder("score-refused-publication")
    capture(
        path / "release-2026-09",
        "2026-09",
        release_page("2026-09", "2026-08-10", FIRST),
        "2026-08-25T15:00:00+00:00",
        {"value": 135.8, "published": "2026-08-10T00:00:00-04:00", "offset": "-04:00"},
    )
    _fixture(
        path,
        "The release shows a date a week before the record was issued",
        ON_TIME,
        {"2026-09-outlook": SHARED_RECORD},
        {"release-2026-09": "release-2026-09", **SHARED_PLAN},
        "publication-not-after-issue",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="a new folder")
    build(parser.parse_args(argv).output)


if __name__ == "__main__":
    main()
