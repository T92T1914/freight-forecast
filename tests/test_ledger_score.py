"""Scoring follows the declared protocol, and every refusal names its rule.

Every page and declaration here is synthetic. The two committed records are only read
or copied, and the values they are scored against in these tests are invented.
"""

import json
import re
import shutil
from datetime import datetime
from pathlib import Path

import pytest

from src import bts_release, ledger, ledger_score
from src.bts_release import schedule_url
from src.ledger import Ledger
from src.provenance import digest
from tools import score_fixtures as fixtures

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures"
RELEASE = FIXTURES / "score-release"
KIND = "synthetic_fixture"
TARGET = "2026-09"
RECORD = "2026-09-outlook"
PAGE = fixtures.release_page(TARGET, "2026-11-12", fixtures.FIRST)
REFUSALS = {
    path.parent.name: json.loads(path.read_bytes())["refused_by"]
    for path in FIXTURES.glob("score-refused-*/fixture.json")
}


def at(value):
    return datetime.fromisoformat(value)


NOW = at(fixtures.ON_TIME)


def files(folder):
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file()
    }


def edit(path, change):
    value = json.loads(path.read_bytes())
    change(value)
    path.write_text(json.dumps(value), encoding="utf-8")


@pytest.fixture
def data(tmp_path):
    """One record and a schedule, laid out like the repository, with no release."""
    folder = tmp_path / "data"
    record = json.loads((RELEASE / f"{RECORD}.json").read_bytes())
    add_record(folder, RECORD, record)
    shutil.copytree(RELEASE / "schedule-2026", folder / "bts-captures/schedule")
    return folder


def add_record(data, name, record):
    book = Ledger(data / "ledger" / name / "ledger.sqlite")
    event = book.append("issuance", record["key"], record["payload"])
    book.export(data / "ledger" / name / "ledger.json")
    return event


def capture(data, name="release", *, page=PAGE, when=fixtures.ON_TIME, **review):
    declared = {**fixtures.LOWER_BOUND, **review}
    fixtures.capture(data / "bts-captures" / name, TARGET, page, when, declared)
    return data / "bts-captures" / name


def plan(data, when, name="later", planned=fixtures.PLANNED):
    fixtures.capture_plan(data / "bts-captures" / name, planned, when)


def score(data, now=NOW):
    ledger_score.score_target(data, data / "ledger-scores", KIND, TARGET, now)


def card(data, now=NOW):
    return ledger_score.build_scorecard(data, data / "ledger-scores", KIND, now, ())


def row(data, now=NOW):
    return next(item for item in card(data, now)["records"] if item["record"] == RECORD)


def refused(rule, action, *arguments, **options):
    with pytest.raises(ledger_score.Refusal) as caught:
        action(*arguments, **options)
    assert caught.value.rule == rule, str(caught.value)
    return str(caught.value)


# The committed fixtures


def test_on_time_release_matches_its_saved_scorecard(capsys):
    assert ledger_score.main(["--fixture", str(RELEASE), "--check"]) == 0
    assert "missed by 5.8, the same month last year by 10.8" in capsys.readouterr().out


def test_saved_scorecard_holds_the_declared_counts_and_errors():
    saved = json.loads((RELEASE / "scorecard.json").read_bytes())
    assert saved["counts"] == {
        "committed": 4,
        "excluded": 0,
        "repeat": 1,
        "scored": 1,
        "pending": 1,
        "missing": 1,
        "lost": 2,
    }
    rows = {item["record"]: item for item in saved["records"]}
    result = rows[RECORD]["score"]
    assert result["first_release"] == 135.8
    assert result["absolute_error"] == 5.8
    assert result["same_month_last_year_absolute_error"] == 10.8
    assert result["published_at_is_lower_bound"] is True
    assert rows[RECORD]["window"] == {"opens": "2026-11-12", "closes": "2026-12-09"}
    assert saved["significance_test"]["run"] is False
    assert saved["significance_test"]["minimum_scored"] == 24
    assert saved["reference"]["mean_absolute_error"] == 2.282
    assert "No test compares" in saved["reference"]["use"]


def test_reference_is_the_error_the_horizon_report_states():
    report = (ROOT / ledger_score.REFERENCE["source"]).read_text(encoding="utf-8")
    assert str(ledger_score.REFERENCE["mean_absolute_error"]) in report


@pytest.mark.parametrize("name", sorted(REFUSALS))
def test_each_refusal_fixture_exits_two_and_names_its_rule(name, capsys):
    assert ledger_score.main(["--fixture", str(FIXTURES / name), "--check"]) == 2
    assert capsys.readouterr().out.startswith(f"Refused by {REFUSALS[name]}: ")


def test_fixtures_cover_every_refusal_the_protocol_lists():
    assert set(REFUSALS.values()) == {
        "capture-before-issue",
        "capture-outside-window",
        "target-ended-at-issue",
        "publication-not-after-issue",
        "no-first-release",
        "corrected-release",
    }


def test_document_lists_every_rule_the_command_names():
    code = Path(ledger_score.__file__).read_text(encoding="utf-8")
    text = (ROOT / "docs/prospective-ledger.md").read_text(encoding="utf-8")
    rules = set(re.findall(r'Refusal\(\s*"([a-z-]+)"', code))
    assert rules == set(re.findall(r"^\| `([a-z-]+)` \|", text, re.MULTILINE))


def test_committed_fixtures_are_the_bytes_the_builder_writes(tmp_path):
    fixtures.build(tmp_path / "rebuilt")
    built = files(tmp_path / "rebuilt")
    committed = {
        f"{folder.name}/{name}": raw
        for folder in FIXTURES.glob("score-*")
        for name, raw in files(folder).items()
    }
    # The expected scorecard was checked by hand and does not come from the builder.
    del committed["score-release/scorecard.json"]
    assert built == committed


def test_builder_never_writes_into_an_existing_folder(tmp_path):
    with pytest.raises(FileExistsError):
        fixtures.build(tmp_path)


def test_changed_saved_scorecard_exits_one(tmp_path, capsys):
    folder = tmp_path / "score-release"
    shutil.copytree(RELEASE, folder)
    edit(folder / "scorecard.json", lambda saved: saved["counts"].update(scored=2))
    assert ledger_score.main(["--fixture", str(folder), "--check"]) == 1
    assert "differs" in capsys.readouterr().out


# Appending the observation


def test_score_is_a_copy_and_the_record_keeps_its_bytes(data):
    capture(data)
    before = files(data / "ledger")
    score(data)
    assert files(data / "ledger") == before
    original = Ledger.open_readonly(data / "ledger" / RECORD / "ledger.sqlite").events()
    folder = data / "ledger-scores" / RECORD
    assert sorted(files(folder)) == ["candidate.json", "ledger.json", "ledger.sqlite"]
    scored = Ledger.open_readonly(folder / "ledger.sqlite").events()
    assert scored[:-1] == original
    assert scored[-1]["kind"] == "observation"
    assert scored[-1]["payload"]["vintage_kind"] == "first_release"
    assert scored[-1]["payload"]["value"] == 135.8
    assert not list((data / "ledger-scores").glob(".scoring-*"))


def test_scoring_again_writes_nothing(data):
    capture(data)
    score(data)
    before = files(data / "ledger-scores")
    score(data)
    assert files(data / "ledger-scores") == before


def test_failed_append_leaves_no_partial_score(data, monkeypatch):
    capture(data)

    def fail(*arguments, **options):
        raise OSError("disk full")

    monkeypatch.setattr(Ledger, "export", fail)
    with pytest.raises(OSError, match="disk full"):
        score(data)
    assert not list((data / "ledger-scores").iterdir())


def test_observation_that_its_capture_does_not_produce_is_refused(data):
    folder = capture(data)
    score(data)
    edit(
        folder / "review.json",
        lambda saved: saved["first_release"].update(basis="Another basis"),
    )
    refused("score-changed", score, data)
    refused("score-changed", card, data)


def exclude(folder, event):
    """Append a correction the way the ledger allows, and export it."""
    book = Ledger(folder / "ledger.sqlite")
    issued = book.events()[0]["event_id"]
    book.append(
        "correction",
        "by-hand",
        {
            "issuance_id": issued,
            "target_event_id": event["event_id"],
            "action": "exclude_from_evaluation",
            "reason": "Synthetic reason",
        },
    )
    book.export(folder / "ledger.json")


@pytest.mark.parametrize("position", [0, 1])
def test_scored_copy_corrected_by_hand_is_refused(data, position):
    capture(data)
    score(data)
    folder = data / "ledger-scores" / RECORD
    events = Ledger.open_readonly(folder / "ledger.sqlite").events()
    exclude(folder, events[position])
    refused("score-changed", score, data)
    refused("score-changed", card, data)


@pytest.mark.parametrize("name", ["ledger.json", "candidate.json", "ledger.sqlite"])
def test_altered_scored_copy_is_refused(data, name):
    capture(data)
    score(data)
    (data / "ledger-scores" / RECORD / name).write_bytes(b'{"events": []}')
    refused("score-changed", card, data)


@pytest.mark.parametrize("name", ["ledger", "ledger-scores"])
def test_altered_rows_of_an_export_are_refused(data, name):
    capture(data)
    score(data)
    edit(
        data / name / RECORD / "ledger.json",
        lambda saved: saved["rows"][0]["issuance"].update(prediction=135.8),
    )
    rule = "record-changed" if name == "ledger" else "score-changed"
    refused(rule, card, data)


@pytest.mark.parametrize("field", ["capture_id", "status", "review_sha256"])
def test_altered_candidate_is_refused(data, field):
    capture(data)
    score(data)
    edit(
        data / "ledger-scores" / RECORD / "candidate.json",
        lambda saved: saved.update({field: "changed"}),
    )
    refused("score-changed", card, data)


def test_reworded_tool_text_does_not_change_a_score(data, monkeypatch):
    capture(data)
    score(data)
    monkeypatch.setattr(bts_release, "LIMITATION", "Other words")
    assert row(data)["state"] == "scored"


@pytest.mark.parametrize("field", ["prepared_at", "limitation", "retry"])
def test_candidate_without_one_of_its_fields_is_refused(data, field):
    capture(data)
    score(data)
    path = data / "ledger-scores" / RECORD / "candidate.json"
    edit(path, lambda saved: saved.pop(field))
    refused("score-changed", card, data)


def test_leftover_staging_folder_does_not_stop_the_scorecard(data):
    capture(data)
    score(data)
    (data / "ledger-scores/.scoring-left").mkdir()
    assert row(data)["state"] == "scored"


def test_score_without_its_record_is_refused(data):
    capture(data)
    score(data)
    shutil.move(data / "ledger" / RECORD, data / "aside")
    assert "no record" in refused("record-changed", card, data)


def test_hidden_score_without_its_record_is_refused(data):
    capture(data)
    score(data)
    scores = data / "ledger-scores"
    shutil.move(scores / RECORD, scores / f".{RECORD}")
    assert "no record" in refused("record-changed", card, data)


def test_scored_copy_of_another_record_is_refused(data):
    capture(data)
    score(data)
    record = json.loads((RELEASE / f"{RECORD}-again.json").read_bytes())
    add_record(data, "again", record)
    shutil.copytree(data / "ledger-scores" / RECORD, data / "ledger-scores" / "again")
    assert "again" in refused("score-changed", card, data)


def test_removed_score_is_written_again_with_the_same_value(data):
    folder = capture(data)
    score(data)
    edit(
        folder / "review.json",
        lambda saved: saved["first_release"].update(basis="A repaired basis"),
    )
    refused("score-changed", card, data)
    shutil.rmtree(data / "ledger-scores" / RECORD)
    score(data)
    assert row(data)["score"]["first_release"] == 135.8


def test_retained_capture_without_its_score_stops_the_scorecard(data):
    capture(data)
    assert "--target 2026-09" in refused("unscored-capture", card, data)


def test_later_evidence_against_a_score_stops_the_scorecard(data):
    capture(data, when="2026-12-04T15:00:00+00:00")
    plan(data, "2026-12-04T16:00:00+00:00")
    score(data, at("2026-12-05T00:00:00+00:00"))
    moved = {**fixtures.PLANNED, "2026-10": "2026-12-02"}
    plan(data, "2026-12-06T15:00:00+00:00", "moved", moved)
    now = at("2026-12-07T00:00:00+00:00")
    refused("capture-outside-window", card, data, now)
    refused("capture-outside-window", score, data, now)


def test_observation_review_runs_before_the_append(data, monkeypatch):
    capture(data)
    monkeypatch.setattr(
        Ledger,
        "review_observation",
        lambda *arguments: {"status": "rejected", "reason": "synthetic"},
    )
    assert "synthetic" in refused("observation-review", score, data)
    assert not list((data / "ledger-scores").iterdir())


# Which capture is the first release


def test_later_revision_does_not_change_the_score(data):
    capture(data)
    shutil.copytree(
        FIXTURES / "score-refused-revision/release-2026-10",
        data / "bts-captures/october",
    )
    later = at(fixtures.AFTER_NEXT)
    score(data, later)
    assert row(data, later)["window"]["closes"] == "2026-12-09"
    assert row(data, later)["score"]["first_release"] == 135.8


def test_earliest_capture_in_the_window_is_final(data):
    revised = PAGE.replace(b"<td>135.8</td>", b"<td>138.1</td>")
    later = "2026-11-20T15:00:00+00:00"
    capture(data, "a-later", page=revised, when=later, value=138.1)
    capture(data, "b-first")
    plan(data, later)
    score(data, at(later))
    assert row(data, at(later))["score"]["first_release"] == 135.8


def test_unreviewed_first_capture_is_not_passed_over_for_a_later_one(data):
    revised = PAGE.replace(b"<td>135.8</td>", b"<td>138.1</td>")
    later = "2026-11-20T15:00:00+00:00"
    fixtures.capture(
        data / "bts-captures/first", TARGET, PAGE, "2026-11-13T15:00:00+00:00"
    )
    capture(data, "second", page=revised, when=later, value=138.1)
    refused("observation-review", score, data, at(later))


@pytest.mark.parametrize(
    "when,inside",
    [
        ("2026-11-12T04:59:59+00:00", False),
        ("2026-11-12T05:00:00+00:00", True),
        ("2026-12-09T04:59:59+00:00", True),
        ("2026-12-09T05:00:00+00:00", False),
    ],
)
def test_window_is_read_in_eastern_calendar_days(data, when, inside):
    now = at("2026-12-20T00:00:00+00:00")
    plan(data, "2026-12-19T15:00:00+00:00")
    capture(data, when=when)
    if inside:
        score(data, now)
    else:
        refused("capture-outside-window", score, data, now)


def test_next_release_closes_the_window_even_before_its_planned_day(data):
    early = fixtures.release_page("2026-10", "2026-12-01", fixtures.REVISED)
    when = "2026-12-02T15:00:00+00:00"
    fixtures.capture(data / "bts-captures/october", "2026-10", early, when)
    capture(data, when=when)
    assert "2026-12-01" in refused("capture-outside-window", score, data, at(when))


def test_page_that_links_to_a_later_release_is_outside_the_window(data):
    link = f'<a href="{fixtures.release_url("2026-10")}">Next</a></body>'.encode()
    capture(data, page=PAGE.replace(b"</body>", link))
    assert "links to" in refused("capture-outside-window", score, data)


def test_link_to_an_earlier_release_does_not_close_the_window(data):
    link = f'<a href="{fixtures.release_url("2026-08")}">Last</a></body>'.encode()
    capture(data, page=PAGE.replace(b"</body>", link))
    score(data)


def test_latest_schedule_copy_sets_the_closing_day(data):
    moved = {**fixtures.PLANNED, "2026-10": "2026-12-16"}
    when = "2026-12-10T15:00:00+00:00"
    plan(data, when, planned=moved)
    capture(data, when=when)
    score(data, at(when))
    assert row(data, at(when))["window"]["closes"] == "2026-12-16"


@pytest.mark.parametrize(
    "copied,enough",
    [("2026-11-15T04:59:59+00:00", False), ("2026-11-15T05:00:00+00:00", True)],
)
def test_schedule_copy_has_to_be_as_recent_as_the_capture(tmp_path, copied, enough):
    folder = tmp_path / "data"
    record = json.loads((RELEASE / f"{RECORD}.json").read_bytes())
    add_record(folder, RECORD, record)
    now = at("2026-11-16T00:00:00+00:00")
    # November 15 in US Eastern time.
    capture(folder, when="2026-11-15T05:00:00+00:00")
    refused("schedule-not-retained", score, folder, now)
    plan(folder, copied)
    if enough:
        score(folder, now)
    else:
        refused("schedule-not-retained", score, folder, now)
        assert row(folder, now)["state"] == "pending"


def test_server_clock_can_only_move_a_capture_out_of_the_window(data):
    when = "2026-12-08T15:00:00+00:00"
    plan(data, "2026-12-10T15:00:00+00:00")
    now = at("2026-12-11T00:00:00+00:00")
    folder = capture(data, when=when)

    def served(value):
        def change(saved):
            saved["response_headers"]["Date"] = value
            saved.pop("capture_id")
            saved["capture_id"] = digest(saved)

        edit(folder / "capture.json", change)

    served("Thu, 10 Dec 2026 15:00:00 GMT")
    refused("capture-outside-window", score, data, now)
    for cached in ("Mon, 02 Nov 2026 15:00:00 GMT", "not a date"):
        served(cached)
        assert row_refused_as_unscored(data, now)


def row_refused_as_unscored(data, now):
    return refused("unscored-capture", card, data, now)


@pytest.mark.parametrize(
    "note",
    [
        "Revised November 19, 2026.",
        "Updated on November 19, 2026 with a new September value.",
        "This release replaces the release of November 12, 2026.",
        "Correcting the September value.",
    ],
)
def test_page_that_says_it_was_changed_is_refused(data, note):
    page = PAGE.replace(b"<table>", f"<p>{note}</p><table>".encode())
    capture(data, page=page)
    assert note[-15:] in refused("corrected-release", score, data)


def test_quoted_wording_lets_an_ordinary_page_through(data):
    note = b"<p>Truck tonnage was corrected for weather effects.</p><table>"
    folder = capture(data, page=PAGE.replace(b"<table>", note))
    message = refused("corrected-release", score, data)
    phrases = json.loads(message.split("wording_read: ")[1])
    assert len(phrases) == 1
    edit(
        folder / "review.json",
        lambda saved: saved["first_release"]["wording_read"].extend(phrases),
    )
    score(data)


@pytest.mark.parametrize("read", [None, False, "yes"])
def test_a_person_has_to_state_that_the_whole_page_was_read(data, read):
    note = b"<p>The September figure on this page is new.</p><table>"
    folder = capture(data, page=PAGE.replace(b"<table>", note))
    edit(
        folder / "review.json",
        lambda saved: saved["first_release"].update(whole_page_read=read),
    )
    assert "whole_page_read" in refused("corrected-release", score, data)


def test_one_refusal_shows_everything_a_person_has_to_declare(data):
    folder = capture(data)

    def clear(saved):
        del saved["first_release"]["whole_page_read"]
        del saved["first_release"]["wording_read"]

    edit(folder / "review.json", clear)
    message = refused("corrected-release", score, data)
    assert "whole_page_read" in message and "Revisions: Earlier months" in message


def test_refusal_asks_for_no_phrase_once_each_one_is_quoted(data):
    folder = capture(data)
    edit(
        folder / "review.json",
        lambda saved: saved["first_release"].update(whole_page_read=False),
    )
    message = refused("corrected-release", score, data)
    assert "whole_page_read" in message and "wording_read" not in message


@pytest.mark.parametrize("read", [None, [], "Revisions"])
def test_every_phrase_has_to_be_quoted(data, read):
    folder = capture(data)
    edit(
        folder / "review.json",
        lambda saved: saved["first_release"].update(wording_read=read),
    )
    refused("corrected-release", score, data)


# The declaration beside the capture


@pytest.mark.parametrize(
    "change,rule",
    [
        ({"sha256": "0" * 64}, "publication-receipt"),
        ({"url": "https://example.invalid/other"}, "publication-receipt"),
        ({"published_at": "2026-11-12T09:00:00-05:00"}, "publication-time"),
        ({"published_at": "2026-11-12"}, "publication-time"),
        ({"basis": "The release time"}, "publication-time"),
        ({"role": "scheduled_publication"}, "observation-review"),
        ({"timezone_basis": ""}, "observation-review"),
    ],
)
def test_publication_has_to_follow_the_protocol(data, change, rule):
    folder = capture(data)
    edit(folder / "review.json", lambda saved: saved["publication"].update(change))
    refused(rule, score, data)
    assert row(data)["state"] == "pending"


@pytest.mark.parametrize("name", ["article:published_time", "DatePublished"])
def test_time_the_release_states_is_recorded(data, name):
    stated = "2026-11-12T09:00:00-05:00"
    meta = f'<meta property="{name}" content="{stated}"></head>'
    capture(data, page=PAGE.replace(b"</head>", meta.encode()), published=stated)
    score(data)
    result = row(data)["score"]
    assert result["published_at"] == stated
    assert result["published_at_is_lower_bound"] is False


@pytest.mark.parametrize(
    "attributes",
    ['name="publish_date" property="other"', 'name="date" property="published_time"'],
)
def test_either_attribute_can_mark_the_release_time(data, attributes):
    stated = "2026-11-12T09:00:00-05:00"
    meta = f'<meta {attributes} content="{stated}"></head>'
    capture(data, page=PAGE.replace(b"</head>", meta.encode()), published=stated)
    score(data)
    assert row(data)["score"]["published_at"] == stated


@pytest.mark.parametrize("name", ["datetime", "property='published_time' content"])
def test_time_element_leaves_the_lower_bound(data, name):
    note = f"<time {name}='2026-11-12T09:00:00-05:00'>9:00 AM</time><table>"
    capture(data, page=PAGE.replace(b"<table>", note.encode()))
    score(data)
    assert row(data)["score"]["published_at_is_lower_bound"] is True


def test_refusal_speaks_only_of_the_tags_the_capture_keeps(data):
    stated = "2026-11-12T09:00:00-05:00"
    meta = f'<meta name="other" property="published_time" content="{stated}"></head>'
    capture(data, page=PAGE.replace(b"</head>", meta.encode()), published=stated)
    message = refused("publication-time", score, data)
    assert "the meta tags kept in release.json state no time" in message


def test_lower_bound_is_refused_when_the_release_states_a_time(data):
    meta = b'<meta name="publish_date" content="2026-11-12T09:00:00-05:00"></head>'
    capture(data, page=PAGE.replace(b"</head>", meta))
    assert "T09:00:00-05:00" in refused("publication-time", score, data)


@pytest.mark.parametrize("stated", ["2026-11-10T09:00:00", "2026-11-12T00:00:00"])
def test_another_day_or_midnight_is_not_a_release_time(data, stated):
    meta = f'<meta name="publish_date" content="{stated}-05:00"></head>'
    capture(data, page=PAGE.replace(b"</head>", meta.encode()))
    score(data)
    assert row(data)["score"]["published_at_is_lower_bound"] is True


@pytest.mark.parametrize("issued,late", [("03:59:59", False), ("04:00:00", True)])
def test_publication_has_to_be_strictly_after_the_issue_time(tmp_path, issued, late):
    folder = tmp_path / "data"
    record = fixtures.record(TARGET, f"2026-08-10T{issued}+00:00")
    add_record(folder, RECORD, record)
    page = fixtures.release_page(TARGET, "2026-08-10", fixtures.FIRST)
    published = "2026-08-10T00:00:00-04:00"
    when = "2026-08-25T15:00:00+00:00"
    capture(folder, page=page, when=when, published=published, offset="-04:00")
    plan(folder, fixtures.ON_TIME)
    if late:
        refused("publication-not-after-issue", score, folder)
    else:
        score(folder)


@pytest.mark.parametrize(
    "issued,ended",
    [("2026-09-30T23:59:59+00:00", False), ("2026-10-01T00:00:00+00:00", True)],
)
def test_target_month_ends_at_midnight_utc(tmp_path, issued, ended):
    folder = tmp_path / "data"
    add_record(folder, RECORD, fixtures.record(TARGET, issued, horizon=1))
    capture(folder)
    plan(folder, fixtures.ON_TIME)
    if ended:
        refused("target-ended-at-issue", score, folder)
    else:
        score(folder)


def test_record_that_cannot_be_scored_does_not_block_its_month(data):
    late = fixtures.record(TARGET, "2026-10-20T12:00:00+00:00", horizon=1)
    add_record(data, "nowcast", late)
    capture(data)
    score(data)
    rows = {item["record"]: item for item in card(data)["records"]}
    assert rows[RECORD]["state"] == "scored"
    assert rows["nowcast"]["state"] == "pending"
    assert rows["nowcast"]["reason"].startswith("target-ended-at-issue")


@pytest.mark.parametrize("raw", [None, b"", b"[]", b"{}", b'{"publication": null}'])
def test_unusable_review_is_refused(data, raw):
    folder = data / "bts-captures/release"
    fixtures.capture(folder, TARGET, PAGE, fixtures.ON_TIME)
    if raw is not None:
        (folder / "review.json").write_bytes(raw)
    refused("observation-review", score, data)


# Retained bytes


def test_altered_capture_is_refused(data):
    folder = capture(data)
    (folder / "body.bin").write_bytes(PAGE.replace(b"135.8", b"130.0"))
    refused("damaged-capture", score, data)


def test_attempt_without_a_receipt_or_failure_record_is_refused(data):
    folder = capture(data, "first")
    (folder / "capture.json").unlink()
    revised = PAGE.replace(b"<td>135.8</td>", b"<td>138.1</td>")
    capture(data, "second", page=revised, value=138.1)
    assert "first" in refused("damaged-capture", score, data)


def test_failed_attempt_is_passed_over(data):
    folder = data / "bts-captures/failed"
    with pytest.raises(ValueError):
        fixtures.capture(folder, TARGET, b"<html></html>", fixtures.ON_TIME)
    capture(data)
    score(data)


def test_clocks_after_the_present_are_refused(data):
    before = at("2026-11-13T14:59:59+00:00")
    assert "current clock" in refused("damaged-capture", card, data, before)
    before = at("2026-08-17T11:59:59+00:00")
    assert "current clock" in refused("record-changed", card, data, before)


def test_fixture_with_a_real_record_is_refused(tmp_path):
    folder = tmp_path / "score-release"
    shutil.copytree(RELEASE, folder)
    edit(
        folder / f"{RECORD}.json",
        lambda saved: saved["payload"].update(evidence_kind="real_issuance"),
    )
    with pytest.raises(ValueError, match="labeled synthetic_fixture"):
        ledger_score.main(["--fixture", str(folder)])


def test_observation_in_a_committed_record_is_refused(data):
    capture(data)
    score(data)
    for name in ("ledger.sqlite", "ledger.json"):
        shutil.copyfile(
            data / "ledger-scores" / RECORD / name, data / "ledger" / RECORD / name
        )
    assert "scored copy" in refused("record-changed", card, data)


def test_altered_record_is_refused(data):
    capture(data)
    edit(
        data / "ledger" / RECORD / "ledger.json",
        lambda saved: saved["events"][0]["payload"].update(prediction=135.8),
    )
    refused("record-changed", score, data)


def test_record_of_another_evidence_kind_is_refused(data):
    capture(data)
    refused(
        "record-changed",
        ledger_score.build_scorecard,
        data,
        data / "ledger-scores",
        "real_issuance",
        NOW,
        (),
    )


def test_month_without_a_record_is_refused(data):
    refused(
        "no-selected-record",
        ledger_score.score_target,
        data,
        data / "ledger-scores",
        KIND,
        "2026-11",
        NOW,
    )


# Counts


def test_excluded_record_hands_its_target_to_the_next_one(data):
    record = json.loads((RELEASE / f"{RECORD}-again.json").read_bytes())
    add_record(data, "again", record)
    assert [item["state"] for item in card(data)["records"]] == ["pending", "repeat"]
    folder = data / "ledger" / RECORD
    exclude(folder, Ledger.open_readonly(folder / "ledger.sqlite").events()[0])
    result = card(data)
    assert [item["state"] for item in result["records"]] == ["excluded", "pending"]
    assert result["counts"]["excluded"] == result["counts"]["pending"] == 1
    assert result["records"][0]["reason"] == "excluded: Synthetic reason"


def test_record_excluded_after_its_score_says_so(data):
    capture(data)
    score(data)
    folder = data / "ledger" / RECORD
    exclude(folder, Ledger.open_readonly(folder / "ledger.sqlite").events()[0])
    result = row(data)
    assert result["state"] == "excluded" and result["score"] is None
    assert result["reason"] == "excluded after it was scored: Synthetic reason"


@pytest.mark.parametrize(
    "copied,state",
    [
        ("2026-12-09T04:59:59+00:00", "pending"),
        ("2026-12-09T05:00:00+00:00", "missing"),
    ],
)
def test_schedule_copy_from_the_closing_day_makes_a_record_missing(data, copied, state):
    plan(data, copied)
    assert row(data, at("2027-01-01T00:00:00+00:00"))["state"] == state


def test_planned_day_alone_never_makes_a_record_missing(data):
    result = row(data, at("2027-06-01T00:00:00+00:00"))
    assert result["state"] == "pending"
    assert result["window"] == {"opens": "2026-11-12", "closes": "2026-12-09"}


# The committed records, copied, with an invented December and January release


REAL_PLAN = {
    "2026-11": "2027-01-08",
    "2026-12": "2027-02-10",
    "2027-01": "2027-03-10",
    "2027-02": "2027-04-08",
}


def pin(monkeypatch, instant):
    """Move the clocks of the ledger and of the scorer to one instant."""

    class Pinned(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls.fromisoformat(instant).astimezone(tz)

    monkeypatch.setattr(ledger, "datetime", Pinned)
    monkeypatch.setattr(ledger_score, "datetime", Pinned)


def real_release(data, target, value, when):
    """An invented release reviewed the way a real one has to be."""
    day = REAL_PLAN[target]
    page = fixtures.release_page(target, day, ((target, value),))
    folder = data / "bts-captures" / target
    offset = "-05:00"
    published = f"{day}T00:00:00{offset}"
    fixtures.capture(
        folder, target, page, when, {"value": value, "published": published}
    )
    edit(
        folder / "review.json",
        lambda saved: saved.update(evidence_scope="reviewed_source_declaration"),
    )


@pytest.fixture
def real(tmp_path, monkeypatch):
    """Copies of the two real records, on the day the January data is due."""
    data = tmp_path / "data"
    for name in ("2026-12-outlook", "2027-01-outlook"):
        shutil.copytree(ROOT / "data/ledger" / name, data / "ledger" / name)
    url = fixtures.SCHEDULE_URL.replace("2026", "2027")
    monkeypatch.setattr(fixtures, "SCHEDULE_URL", url)
    page = fixtures.schedule_page
    monkeypatch.setattr(
        fixtures,
        "schedule_page",
        lambda planned: page(planned).replace(b"Index 2026", b"Index 2027"),
    )
    assert schedule_url(url)[0] == "2027"
    pin(monkeypatch, "2027-03-10T15:00:00+00:00")
    return data


def test_december_record_can_be_scored_on_the_day_of_its_release(
    real, monkeypatch, capsys
):
    now = "2027-02-10T15:00:00+00:00"
    pin(monkeypatch, now)
    fixtures.capture_plan(real / "bts-captures/schedule", REAL_PLAN, now)
    real_release(real, "2026-12", 137.3, now)
    before = files(real)
    assert ledger_score.main(["--target", "2026-12", "--check"], real) == 0
    assert files(real) == before
    assert ledger_score.main(["--target", "2026-12"], real) == 0
    assert "missed by 1.5, the same month last year by 0.3" in capsys.readouterr().out
    saved = json.loads((real / "ledger-scores/scorecard.json").read_bytes())
    states = {item["target_month"]: item["state"] for item in saved["records"]}
    assert states == {"2026-12": "scored", "2027-01": "pending"}
    assert saved["lost"] == ["2026-09", "2026-11"] and saved["counts"]["lost"] == 2
    assert saved["records"][1]["window"] == {
        "opens": "2027-03-10",
        "closes": "2027-04-08",
    }
    assert {name: raw for name, raw in files(real).items() if name in before} == before
    pin(monkeypatch, "2027-06-01T15:00:00+00:00")
    assert ledger_score.main(["--check"], real) == 0


def test_check_finds_evidence_added_after_the_scorecard(real, capsys):
    now = "2027-03-10T15:00:00+00:00"
    shutil.move(real / "ledger/2027-01-outlook", real / "aside")
    assert ledger_score.main([], real) == 0
    assert ledger_score.main(["--check"], real) == 0
    shutil.move(real / "aside", real / "ledger/2027-01-outlook")
    assert ledger_score.main(["--check"], real) == 1
    assert "differs" in capsys.readouterr().out
    fixtures.capture_plan(real / "bts-captures/schedule", REAL_PLAN, now)
    real_release(real, "2027-01", 136.0, now)
    assert ledger_score.main(["--check"], real) == 2
    assert "unscored-capture" in capsys.readouterr().out


def test_refused_scorecard_leaves_no_score_behind(real, capsys):
    now = "2027-03-10T15:00:00+00:00"
    fixtures.capture_plan(real / "bts-captures/schedule", REAL_PLAN, now)
    # The December release was captured in its window and is scored a month late.
    real_release(real, "2026-12", 137.3, "2027-02-10T15:00:00+00:00")
    real_release(real, "2027-01", 136.0, now)
    assert ledger_score.main(["--target", "2026-12"], real) == 2
    assert "Refused by unscored-capture: 2027-01-outlook" in capsys.readouterr().out
    assert not (real / "ledger-scores").exists()
    both = ["--target", "2026-12", "--target", "2027-01"]
    assert ledger_score.main(both, real) == 0
    saved = json.loads((real / "ledger-scores/scorecard.json").read_bytes())
    assert saved["counts"]["scored"] == 2


def test_synthetic_review_cannot_score_a_real_record(real, capsys):
    now = "2027-03-10T15:00:00+00:00"
    fixtures.capture_plan(real / "bts-captures/schedule", REAL_PLAN, now)
    real_release(real, "2027-01", 136.0, now)
    edit(
        real / "bts-captures/2027-01/review.json",
        lambda saved: saved.update(evidence_scope="synthetic_rehearsal"),
    )
    assert ledger_score.main(["--target", "2027-01"], real) == 2
    assert "Refused by observation-review" in capsys.readouterr().out


def test_records_without_a_release_are_pending_and_a_check_writes_nothing(real, capsys):
    before = files(real)
    assert ledger_score.main(["--target", "2026-12"], real) == 2
    assert "Refused by no-first-release" in capsys.readouterr().out
    assert ledger_score.main(["--check"], real) == 0
    assert "pending 2, missing 0, lost 2" in capsys.readouterr().out
    assert files(real) == before
    assert ledger_score.main([], real) == 0
    assert list(files(real).keys() - before.keys()) == ["ledger-scores/scorecard.json"]
    assert ledger_score.main(["--check"], real) == 0


def test_saved_scorecard_agrees_with_the_committed_records(capsys):
    before = files(ROOT / "data")
    assert ledger_score.main(["--check"]) == 0
    assert "committed" in capsys.readouterr().out
    assert files(ROOT / "data") == before
