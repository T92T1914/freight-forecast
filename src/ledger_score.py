"""Score committed ledger records against first releases, by the declared protocol."""

import argparse
import json
import os
import shutil
import sqlite3
import tempfile
from collections import Counter
from contextlib import suppress
from datetime import UTC, date, datetime, time
from decimal import Decimal
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import NamedTuple
from zoneinfo import ZoneInfo

from src.bts_release import (
    correction_wording,
    linked_releases,
    load_capture,
    load_schedule,
    prepare_candidate,
)
from src.ledger import Ledger, _month, _shift_month, _time

ROOT = Path(__file__).resolve().parents[1]
EASTERN = ZoneInfo("America/New_York")
MINIMUM_SCORED = 24
# The two records of October 14, 2026, lost before either one was observed.
LOST = ("2026-09", "2026-11")
REFERENCE = {
    "label": "Mean three step error of the last observation in a replay, 2020 to 2025",
    "mean_absolute_error": 2.282,
    "source": "docs/horizon-evaluation.md",
    "use": "A labeled reference. No test compares a record against it.",
}
STATES = ("excluded", "repeat", "scored", "pending", "missing")
STAGING = ".scoring-"


class Refusal(ValueError):
    """A named rule that stopped a score."""

    def __init__(self, rule, detail):
        super().__init__(f"{rule}: {detail}")
        self.rule = rule


class Record(NamedTuple):
    folder: str
    database: Path
    event: dict
    outcome: dict | None
    candidate: dict | None
    excluded: str | None
    state: str | None

    @property
    def issuance(self):
        return self.event["payload"]

    @property
    def target(self):
        return self.issuance["target_month"]


class Release(NamedTuple):
    path: Path
    receipt: dict
    facts: dict

    @property
    def target(self):
        return self.facts["target_month"]

    @property
    def displayed(self):
        return date.fromisoformat(self.facts["displayed_bulletin_date"]["date"])

    @property
    def retrieved(self):
        return _time(self.receipt["retrieved_at"])

    @property
    def day(self):
        """The later US Eastern day of the local clock and the server's own clock."""
        instants = [self.retrieved]
        with suppress(KeyError, TypeError, ValueError):
            served = parsedate_to_datetime(self.receipt["response_headers"]["Date"])
            instants.append(served.astimezone(UTC))
        return _eastern_day(max(instants))


class Schedule(NamedTuple):
    path: Path
    receipt: dict
    dates: dict

    @property
    def retrieved(self):
        return _time(self.receipt["retrieved_at"])


class Admission(NamedTuple):
    release: Release
    schedule: Schedule
    closes: date
    key: str
    payload: dict
    candidate: dict
    lower_bound: bool


def _eastern_day(instant):
    return instant.astimezone(EASTERN).date()


def _saved_events(folder):
    """The events of one ledger, once its database and its export agree."""
    view = Ledger.open_readonly(folder / "ledger.sqlite").view()
    exported = json.loads((folder / "ledger.json").read_bytes())
    if any(exported[name] != view[name] for name in ("events", "rows")):
        raise ValueError("the export differs from the database")
    return view["events"]


def _scored_copy(folder, events):
    """The one observation a scored copy adds to its record, and its candidate."""
    try:
        *record, observed = _saved_events(folder)
        candidate = json.loads((folder / "candidate.json").read_bytes())
        if (
            not record
            or record != events[: len(record)]
            or observed["kind"] != "observation"
            or observed["payload_id"] != candidate["observation_payload_id"]
        ):
            raise ValueError("it has to hold its record and one observation")
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError) as error:
        raise Refusal("score-changed", f"{folder.name}: {error}") from error
    return observed, candidate


def _records(data, scores, kind, now):
    """Read every committed record and mark the ones the policy does not select."""
    found = []
    for folder in sorted(path for path in (data / "ledger").iterdir() if path.is_dir()):
        try:
            events = _saved_events(folder)
            issued = [event for event in events if event["kind"] == "issuance"]
            if len(issued) != 1 or issued[0]["payload"]["evidence_kind"] != kind:
                raise ValueError(f"a record folder holds exactly one {kind}")
            if any(event["kind"] == "observation" for event in events):
                raise ValueError("an observation belongs in the scored copy")
            if _time(issued[0]["payload"]["issued_at"]) > now:
                raise ValueError("it was issued after the current clock")
        except (OSError, sqlite3.Error, ValueError, KeyError) as error:
            raise Refusal("record-changed", f"{folder.name}: {error}") from error
        copy = scores / folder.name
        outcome, candidate = (
            _scored_copy(copy, events) if copy.exists() else (None, None)
        )
        found.append(
            Record(
                folder.name,
                folder / "ledger.sqlite",
                issued[0],
                outcome,
                candidate,
                next(
                    (
                        event["payload"]["reason"]
                        for event in events
                        if event["kind"] == "correction"
                    ),
                    None,
                ),
                None,
            )
        )
    names = {record.folder for record in found}
    for copy in sorted(scores.iterdir()) if scores.exists() else ():
        # An interrupted run can leave its staging folder, which is no score.
        staging = copy.name.startswith(STAGING)
        if copy.is_dir() and copy.name not in names and not staging:
            raise Refusal("record-changed", f"{copy.name} has a score and no record")
    selected, seen = [], set()
    for record in sorted(found, key=lambda item: _time(item.issuance["issued_at"])):
        group = tuple(
            record.issuance[name]
            for name in ("series", "units", "target_month", "classification")
        ) + (record.issuance["artifact"]["policy_id"],)
        if record.excluded is not None:
            record = record._replace(state="excluded")
        elif group in seen:
            record = record._replace(state="repeat")
        else:
            seen.add(group)
        selected.append(record)
    return selected


def _sources(data, now):
    """Recheck every completed capture. A failed attempt is never read."""
    releases, schedules = [], []
    captures = data / "bts-captures"
    for folder in sorted(captures.iterdir()) if captures.exists() else ():
        if not folder.is_dir() or (
            (folder / "failed.json").exists() and not (folder / "capture.json").exists()
        ):
            continue
        try:
            if not (folder / "capture.json").exists():
                raise ValueError("the attempt has no receipt and no failure record")
            if (folder / "schedule.json").exists():
                receipt, facts = load_schedule(folder)
                dates = {
                    row["data_period"]: date.fromisoformat(row["release_date"])
                    for row in facts["releases"]
                }
                item = Schedule(folder, receipt, dates)
                schedules.append(item)
            else:
                item = Release(folder, *load_capture(folder))
                releases.append(item)
            if item.retrieved > now:
                raise ValueError("it was retrieved after the current clock")
        except (OSError, ValueError, KeyError) as error:
            raise Refusal("damaged-capture", f"{folder.name}: {error}") from error
    return tuple(
        sorted(items, key=lambda item: item.retrieved)
        for items in (releases, schedules)
    )


def _next_planned(target, schedules):
    """The latest schedule copy that plans the release after the target's own."""
    following = _shift_month(target, 1)
    return next((copy for copy in schedules[::-1] if following in copy.dates), None)


def _next_day(target, releases, copy):
    """The day of the next release. One that already appeared overrides the plan."""
    days = [item.displayed for item in releases if item.target > target]
    if copy is not None:
        days.append(copy.dates[_shift_month(target, 1)])
    return min(days, default=None)


def _window(target, releases, schedules):
    """The first release window as planned, and whether it is known to have closed.

    A planned day can move, so a schedule copy closes a window only when it was
    retrieved on that day or later.
    """
    opening = [copy.dates[target] for copy in schedules if target in copy.dates]
    copy = _next_planned(target, schedules)
    closes = _next_day(target, releases, copy)
    closed = any(item.target > target for item in releases) or (
        copy is not None and _eastern_day(copy.retrieved) >= closes
    )
    return {
        "opens": opening[-1].isoformat() if opening else None,
        "closes": closes.isoformat() if closes else None,
    }, closed


def _outside(release, issued, closes, schedule):
    """The rule that keeps one capture out of the window, or None."""
    if release.retrieved < issued:
        return Refusal(
            "capture-before-issue",
            f"{release.path.name} was retrieved before the record was issued",
        )
    later = [month for month in _linked(release) if month > release.target]
    if release.day < release.displayed:
        reason = f"before the release date {release.displayed}"
    elif closes is not None and release.day >= closes:
        reason = f"on or after the next release, {closes}"
    elif later:
        reason = f"after the {later[0]} release, which it links to"
    elif schedule is None:
        return Refusal(
            "schedule-not-retained",
            f"no BTS schedule retrieved on or after {release.day} plans the "
            f"{_shift_month(release.target, 1)} release",
        )
    else:
        return None
    return Refusal(
        "capture-outside-window",
        f"{release.path.name} was retrieved on {release.day} US Eastern, {reason}",
    )


def _body(release):
    return (release.path / "body.bin").read_bytes()


def _linked(release):
    return linked_releases(_body(release))


def _stated_times(release):
    """Publication instants in the page's meta tags, on the date it shows.

    Midnight is what a date alone turns into, so it does not count as a time.
    """
    instants = set()
    for lead in release.facts["metadata_leads"]:
        attributes = lead["attributes"]
        names = f"{attributes.get('name')} {attributes.get('property')}"
        # A time element or a script is kept with its text, a meta tag without.
        if "text" not in lead and "publish" in names.lower():
            with suppress(ValueError):
                instants.add(_time(attributes.get("content")))
    return {
        item
        for item in instants
        if _eastern_day(item) == release.displayed and item != _midnight(release)
    }


def _midnight(release):
    return datetime.combine(release.displayed, time(), EASTERN)


def _check_publication(release, publication, issued):
    """Hold the publication instant to the protocol. True when it is a lower bound."""
    if (
        publication.get("sha256") != release.receipt["sha256"]
        or publication.get("url") != release.receipt["resolved_url"]
    ):
        raise Refusal(
            "publication-receipt",
            "the publication proof has to be the retained release itself",
        )
    try:
        published = _time(publication.get("published_at"))
    except ValueError as error:
        raise Refusal("publication-time", str(error)) from error
    stated = _stated_times(release)
    bound = _midnight(release)
    if stated and published not in stated:
        raise Refusal(
            "publication-time",
            "the page's meta tags state "
            + " or ".join(item.isoformat() for item in sorted(stated)),
        )
    if not stated and published != bound:
        raise Refusal(
            "publication-time",
            "the meta tags kept in release.json state no time on the release date, so "
            f"the instant has to be {bound.isoformat()}",
        )
    if not stated and "lower bound" not in str(publication.get("basis")):
        raise Refusal(
            "publication-time",
            "a release that shows only a date needs a basis naming a lower bound",
        )
    if published <= issued:
        raise Refusal(
            "publication-not-after-issue",
            f"{published.isoformat()} is not later than the issue time",
        )
    return not stated


def _check_wording(release, declaration):
    """Require a person to have read the page and quoted each suspicious phrase."""
    evidence = declaration["first_release"]
    read = evidence.get("wording_read")
    unread = [
        phrase
        for phrase in correction_wording(_body(release))
        if not isinstance(read, list) or phrase not in read
    ]
    if unread or evidence.get("whole_page_read") is not True:
        quoted = " and quotes these phrases too under wording_read: "
        raise Refusal(
            "corrected-release",
            "a person has to read the whole page. If anything on it says that the page "
            "was changed, the release cannot be scored. Otherwise first_release states "
            "whole_page_read as true" + (quoted + json.dumps(unread) if unread else ""),
        )


def _admit(record, releases, schedules, now):
    """Produce the first release observation of a record, or name what refuses it."""
    issued = _time(record.issuance["issued_at"])
    if issued >= _month(_shift_month(record.target, 1)):
        raise Refusal(
            "target-ended-at-issue",
            f"{record.target} had ended when the record was issued",
        )
    captures = [item for item in releases if item.target == record.target]
    if not captures:
        detail = f"no completed capture of the {record.target} release is retained"
        later = [item.target for item in releases if item.target > record.target]
        if later:
            detail += f", and the {later[0]} release holds only a revision"
        raise Refusal("no-first-release", detail)
    refusals = []
    for release in captures:
        schedule = _next_planned(
            record.target,
            [copy for copy in schedules if _eastern_day(copy.retrieved) >= release.day],
        )
        closes = _next_day(record.target, releases, schedule)
        refusal = _outside(release, issued, closes, schedule)
        if refusal is None:
            break
        refusals.append(refusal)
    else:
        raise refusals[0]
    # From here the earliest capture in the window is final. No later one is tried.
    review = release.path / "review.json"
    try:
        declaration = json.loads(review.read_bytes())
        publication = declaration["publication"]
        publication.get("published_at")
        declaration["first_release"].get("wording_read")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise Refusal(
            "observation-review", f"{release.path.name} has no usable review.json"
        ) from error
    _check_wording(release, declaration)
    lower_bound = _check_publication(release, publication, issued)
    key = "first-release-" + record.folder
    with tempfile.TemporaryDirectory() as temporary:
        event = Path(temporary) / "event.json"
        event.write_text(json.dumps(record.event), encoding="utf-8")
        output = Path(temporary) / "candidate"
        try:
            candidate = prepare_candidate(
                release.path, event, key, output, review=review, clock=lambda: now
            )
        except (OSError, ValueError, KeyError) as error:
            raise Refusal("observation-review", str(error)) from error
        if candidate["status"] != "ready_for_ledger_review":
            raise Refusal("observation-review", "; ".join(candidate["reasons"]))
        payload = json.loads((output / "observation.json").read_bytes())
    return Admission(release, schedule, closes, key, payload, candidate, lower_bound)


def _evidence(candidate):
    """A candidate with its clock and the tool's explanations present but blank."""
    blank = ("prepared_at", "limitation", "retry")
    return {name: None if name in blank else item for name, item in candidate.items()}


def _same_score(record, admission):
    if record.outcome["payload"] != admission.payload or _evidence(
        record.candidate
    ) != _evidence(admission.candidate):
        raise Refusal(
            "score-changed",
            f"the observation in {record.folder} is not the one its capture produces",
        )


def _append(record, admission, scores):
    """Append through the ledger's own gates, in a copy that appears complete."""
    scores.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=STAGING, dir=scores))
    try:
        database = staging / "ledger.sqlite"
        shutil.copyfile(record.database, database)
        review = Ledger.open_readonly(database).review_observation(
            admission.key, admission.payload
        )
        if review["status"] != "admissible":
            raise Refusal("observation-review", str(review.get("reason")))
        ledger = Ledger(database)
        ledger.append("observation", admission.key, admission.payload)
        ledger.export(staging / "ledger.json")
        _write_json(staging / "candidate.json", admission.candidate)
        staging.rename(scores / record.folder)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def score_target(data, scores, kind, target, now):
    """Score each selected record for one target month that its release admits."""
    records = _records(data, scores, kind, now)
    chosen = [item for item in records if item.target == target and item.state is None]
    if not chosen:
        raise Refusal("no-selected-record", f"no selected record targets {target}")
    releases, schedules = _sources(data, now)
    admitted, refusals = [], []
    for record in chosen:
        try:
            admitted.append((record, _admit(record, releases, schedules, now)))
        except Refusal as refusal:
            refusals.append(refusal)
    if not admitted:
        raise refusals[0]
    for record, admission in admitted:
        if record.outcome is None:
            _append(record, admission, scores)
        else:
            _same_score(record, admission)


def _error(value, outcome):
    """Exact decimal distance, so 135.8 against 138.1 is 2.3."""
    return float(abs(Decimal(str(value)) - Decimal(str(outcome))))


def build_scorecard(data, scores, kind, now, lost):
    """Rebuild the scorecard from the records and the retained captures."""
    records = _records(data, scores, kind, now)
    releases, schedules = _sources(data, now)
    rows = []
    for record in records:
        issued = record.issuance
        row = {
            "record": record.folder,
            "issuance_id": record.event["event_id"],
            "target_month": record.target,
            "issued_at": issued["issued_at"],
            "prediction": issued["prediction"],
            "same_month_last_year": issued["seasonal_naive"],
            "state": record.state,
            "window": None,
            "reason": None,
            "score": None,
        }
        rows.append(row)
        if record.excluded is not None:
            after = " after it was scored" if record.outcome is not None else ""
            row["reason"] = f"excluded{after}: {record.excluded}"
        if record.state is not None:
            continue
        row["window"], closed = _window(record.target, releases, schedules)
        try:
            admission = _admit(record, releases, schedules, now)
        except Refusal as refusal:
            if record.outcome is not None:
                raise
            row["state"] = "missing" if closed else "pending"
            row["reason"] = str(refusal)
            continue
        if record.outcome is None:
            raise Refusal(
                "unscored-capture",
                f"{record.folder} can be scored, so add --target {record.target}",
            )
        _same_score(record, admission)
        value = admission.payload["value"]
        row["state"] = "scored"
        row["window"] = {
            "opens": admission.release.displayed.isoformat(),
            "closes": admission.closes.isoformat(),
        }
        row["score"] = {
            "first_release": value,
            "absolute_error": _error(issued["prediction"], value),
            "same_month_last_year_absolute_error": _error(
                issued["seasonal_naive"], value
            ),
            "published_at": admission.payload["source"]["published_at"],
            "published_at_is_lower_bound": admission.lower_bound,
            "retrieved_at": admission.payload["source"]["retrieved_at"],
            "observation_id": record.outcome["event_id"],
            "capture": admission.release.path.name,
            "capture_id": admission.release.receipt["capture_id"],
            "schedule": admission.schedule.path.name,
            "schedule_capture_id": admission.schedule.receipt["capture_id"],
        }
    states = Counter(row["state"] for row in rows)
    return {
        "schema_version": 1,
        "evidence_kind": kind,
        "protocol": "docs/prospective-ledger.md#scoring-protocol",
        "as_of": now.isoformat(),
        "outcome_policy": "first_release",
        "issuance_policy": (
            "earliest issuance not excluded for each series, units, target month, "
            "product and policy"
        ),
        "units": "index_points_2000_average_100",
        "counts": {
            "committed": len(rows),
            **{state: states[state] for state in STATES},
            "lost": len(lost),
        },
        "records": rows,
        "lost": list(lost),
        "reference": REFERENCE,
        "significance_test": {
            "run": False,
            "scored": states["scored"],
            "minimum_scored": MINIMUM_SCORED,
            "reason": (
                f"No test runs before {MINIMUM_SCORED} records are scored, and the "
                "protocol has to declare the test first. A few errors cannot separate "
                "two methods, and three step outlooks issued monthly overlap."
            ),
        },
    }


def _write_json(path, value):
    """Replace one derived file only after its new bytes are complete."""
    encoded = json.dumps(value, indent=2, allow_nan=False) + "\n"
    partial = path.with_name(path.name + ".partial")
    partial.write_bytes(encoded.encode())
    os.replace(partial, path)


def _summary(card):
    counts = ", ".join(f"{name} {count}" for name, count in card["counts"].items())
    lines = [f"Scorecard of {card['evidence_kind']} as of {card['as_of']}", counts]
    for row in card["records"]:
        line = f"{row['target_month']} {row['record']}: {row['state']}"
        if row["score"]:
            score = row["score"]
            line += (
                f". First release {score['first_release']}. The record of "
                f"{row['prediction']} missed by {score['absolute_error']}, the same "
                f"month last year by {score['same_month_last_year_absolute_error']}"
            )
        elif row["reason"]:
            line += f". {row['reason']}"
        lines.append(line)
    reference = card["reference"]
    lines.append(f"{reference['label']}: {reference['mean_absolute_error']}")
    lines.append(card["significance_test"]["reason"])
    return "\n".join(lines)


def _fixture(folder, data):
    """Lay out one synthetic fixture the way the repository keeps real records."""
    spec = json.loads((folder / "fixture.json").read_bytes())
    for name, source in spec["records"].items():
        issuance = json.loads((folder / source).read_bytes())
        if issuance["payload"]["evidence_kind"] != "synthetic_fixture":
            raise ValueError("a fixture record has to be labeled synthetic_fixture")
        ledger = Ledger(data / "ledger" / name / "ledger.sqlite")
        ledger.append("issuance", issuance["key"], issuance["payload"])
        ledger.export(data / "ledger" / name / "ledger.json")
    for name, source in spec["captures"].items():
        shutil.copytree(folder / source, data / "bts-captures" / name)
    return spec


def _run_fixture(folder, check):
    with tempfile.TemporaryDirectory() as temporary:
        data = Path(temporary)
        spec = _fixture(folder, data)
        scores, now = data / "ledger-scores", _time(spec["now"])
        kind = "synthetic_fixture"
        score_target(data, scores, kind, spec["target_month"], now)
        card = build_scorecard(data, scores, kind, now, spec["lost"])
    print(_summary(card))
    return _compare(card, folder / "scorecard.json") if check else 0


def _score_months(data, scores, targets, now):
    for target in targets:
        score_target(data, scores, "real_issuance", target, now)
    return build_scorecard(data, scores, "real_issuance", now, LOST)


def _run_targets(data, targets, check):
    """Rehearse the whole run in a copy, so a refusal leaves nothing written."""
    scores = data / "ledger-scores"
    now = datetime.now(UTC)
    with tempfile.TemporaryDirectory() as temporary:
        trial = Path(temporary) / "ledger-scores"
        if scores.exists():
            shutil.copytree(scores, trial)
        card = _score_months(data, trial, targets, now)
    if not check:
        card = _score_months(data, scores, targets, now)
        _write_json(scores / "scorecard.json", card)
    print(_summary(card))
    if check:
        print("Check only. Nothing was written.")
    return 0


def _run_scorecard(data, check):
    scores = data / "ledger-scores"
    saved = scores / "scorecard.json"
    card = build_scorecard(data, scores, "real_issuance", datetime.now(UTC), LOST)
    print(_summary(card))
    if not check:
        scores.mkdir(parents=True, exist_ok=True)
        _write_json(saved, card)
    elif saved.exists():
        return _compare(card, saved)
    else:
        print("No scorecard is saved. Nothing was written.")
    return 0


def _compare(card, saved):
    """Compare everything but the time at which each scorecard was built."""
    expected = json.loads(saved.read_bytes()) if saved.exists() else {}
    if {**expected, "as_of": card["as_of"]} != card:
        print(f"The saved scorecard {saved.name} is missing or differs.")
        return 1
    print("The saved scorecard matches.")
    return 0


def main(argv=None, data=ROOT / "data"):
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=(
            "Without --target or --fixture the scorecard is rebuilt and nothing is "
            "scored. A refusal names its rule and exits 2. A saved scorecard that "
            "differs under --check exits 1."
        ),
    )
    chosen = parser.add_mutually_exclusive_group()
    chosen.add_argument(
        "--target",
        action="append",
        help="score the selected records for this YYYY-MM, once for each month",
    )
    chosen.add_argument(
        "--fixture", type=Path, help="score one synthetic fixture in a temporary folder"
    )
    parser.add_argument(
        "--check", action="store_true", help="compare or rehearse, and write nothing"
    )
    args = parser.parse_args(argv)
    try:
        if args.fixture:
            return _run_fixture(args.fixture, args.check)
        if args.target:
            return _run_targets(data, args.target, args.check)
        return _run_scorecard(data, args.check)
    except Refusal as refusal:
        print(f"Refused by {refusal}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
