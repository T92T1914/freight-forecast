"""The reading view does not turn fixtures or unknown outcomes into live evidence."""

import json
import shutil
from copy import deepcopy

from src.ledger import Ledger
from tools.presentation import ROOT
from tools.render_ledger_report import render_outputs


def test_report_preserves_categories_and_download_bytes():
    output = render_outputs()
    page = output["ledger.html"].decode()
    assert "0 real issued predictions" in page
    assert "1 retrospective replays" in page
    assert "3 synthetic workflow fixtures" in page
    assert "Unavailable is not zero" in page
    assert "first_release" in page
    assert "last observation beat the fitted model" in page
    assert "independent timestamping" in page
    assert output["ledger.json"] == (ROOT / "docs/ledger-fixture.json").read_bytes()
    assert "Available through" in page and "Observation steps" in page
    assert "Synthetic errors above only exercise the workflow" in page


def test_report_omits_fixture_error_note_when_no_fixture_is_present(tmp_path):
    from src.ledger import Ledger

    path = tmp_path / "empty-ledger-view.json"
    path.write_text(json.dumps(Ledger(tmp_path / "empty.sqlite").view()))
    page = render_outputs(path)["ledger.html"].decode()
    assert "0 synthetic workflow fixtures" in page
    assert "Synthetic errors above" not in page
    assert "Excluded and missing outcomes remain visible" in page


def test_report_escapes_imported_text(tmp_path):
    saved = json.loads((ROOT / "docs/ledger-fixture.json").read_bytes())
    changed = deepcopy(saved)
    changed["rows"][0]["status"] = "<script>bad()</script>"
    path = tmp_path / "view.json"
    path.write_text(json.dumps(changed))
    page = render_outputs(path)["ledger.html"].decode()
    assert "<script>bad()" not in page
    assert "&lt;script&gt;bad()&lt;/script&gt;" in page


def test_report_shows_future_horizon_and_availability_without_inventing_publication(
    tmp_path,
):
    saved = json.loads((ROOT / "docs/ledger-fixture.json").read_bytes())
    changed = deepcopy(saved)
    row = changed["rows"][0]
    row["issuance"].update(
        evidence_kind="real_issuance",
        classification="forecast",
        horizon=3,
        target_month="2026-11",
    )
    row["issuance"]["vintage"]["available_through"] = "2026-08"
    row["issuance"]["source"].update(
        published_at=None,
        publication_verified=False,
        availability_receipt={"kind": "available_by_capture"},
    )
    row.update(status="unobserved", outcome=None)
    path = tmp_path / "render-fixture.json"
    raw = json.dumps(changed).encode()
    path.write_bytes(raw)
    output = render_outputs(path)
    page = output["ledger.html"].decode()
    assert "<td>2026-11</td><td>2026-08</td><td>3</td><td>forecast</td>" in page
    assert "Observed availability only" in page
    assert "not their exact first publication time" in page
    assert "are not counted in that saved view" not in page
    assert output["ledger.json"] == raw


def test_report_lists_committed_real_records_as_awaiting_release():
    output = render_outputs()
    page = output["ledger.html"].decode()
    for target, issued, scorable in (
        ("2026-12", "2026-11-16T17:39:01", "2027-02-10"),
        ("2027-01", "2026-12-16T07:10:15", "2027-03-10"),
    ):
        assert f"<td>{target}</td>" in page
        assert issued in page
        assert f"<td>{scorable}</td>" in page
    assert page.count("<td>Awaiting release</td>") >= 2
    assert "No records in this category" not in page
    assert output["ledger.json"] == (ROOT / "docs/ledger-fixture.json").read_bytes()


def test_lead_count_says_the_committed_records_are_outside_it():
    page = render_outputs()["ledger.html"].decode()
    lead = page.split("<p class='lead'>")[1].split("</p>")[0]
    assert "0 real issued predictions" in lead
    assert "committed in the repository without an outcome are listed below" in lead


def committed(tmp_path):
    """The first two real records, copied, so later ones do not change a test."""
    for name in ("2026-12-outlook", "2027-01-outlook"):
        shutil.copytree(ROOT / "data/ledger" / name, tmp_path / "ledger" / name)
    return tmp_path


def test_public_page_lists_every_committed_record():
    page = render_outputs()["ledger.html"].decode()
    saved = list((ROOT / "data/ledger").glob("*/ledger.json"))
    assert len(saved) >= 2
    for path in saved:
        issued = json.loads(path.read_bytes())["rows"][0]["issuance"]
        assert f"<td>{issued['issued_at']}</td>" in page


def test_report_reads_the_scores_from_the_saved_scorecard(tmp_path):
    committed(tmp_path)
    unscored = render_outputs(data=tmp_path)["ledger.html"].decode()
    assert "None has an outcome" in unscored and "First release" not in unscored
    (tmp_path / "ledger-scores").mkdir()
    pending = {"state": "pending", "window": {"opens": "2027-03-10"}, "score": None}
    # An invented December outcome.
    scored = {
        "state": "scored",
        "window": {"opens": "2027-02-17"},
        "score": {
            "first_release": 137.3,
            "absolute_error": 1.5,
            "same_month_last_year_absolute_error": 0.3,
        },
    }
    card = {
        "records": [
            {"record": "2026-12-outlook", **scored},
            {"record": "2027-01-outlook", **pending},
        ]
    }
    saved = tmp_path / "ledger-scores/scorecard.json"
    saved.write_text(json.dumps(card))
    page = render_outputs(data=tmp_path)["ledger.html"].decode()
    december, january = page.split("Committed real records")[1].split("<tr>")[2:4]
    assert "<td>Scored</td><td>2027-02-10</td>" in december
    moved = "<td>2027-02-17</td><td>137.3</td><td>1.5</td><td>0.3</td>"
    assert moved in december
    header = "Planned or actual release"
    assert header in page and header not in unscored
    assert "<td>Awaiting release</td><td>2027-03-10</td>" in january
    assert january.count("<td>Not scored</td>") == 3
    assert "1 of 2 scored against the first BTS release" in page
    assert "No significance test runs before 24 records are scored" in page
    assert "None has an outcome" not in page
    lead = page.split("<p class='lead'>")[1].split("</p>")[0]
    assert "without an outcome are listed below" in lead
    assert "1 record with a first release score is listed with them." in lead


def test_report_shows_a_missed_release_and_a_later_record(tmp_path):
    committed(tmp_path)
    source = tmp_path / "ledger/2027-01-outlook/ledger.json"
    later = json.loads(source.read_bytes())
    later["rows"][0]["issuance"]["target_month"] = "2027-02"
    source.write_text(json.dumps(later))
    card = {
        "records": [
            {"record": name, "state": state, "window": window, "score": None}
            for name, state, window in (
                ("2026-12-outlook", "missing", None),
                ("2027-01-outlook", "pending", {"opens": "2027-04-08"}),
            )
        ]
    }
    (tmp_path / "ledger-scores").mkdir()
    (tmp_path / "ledger-scores/scorecard.json").write_text(json.dumps(card))
    page = render_outputs(data=tmp_path)["ledger.html"].decode()
    assert "<td>No first release captured</td><td>2027-02-10</td>" in page
    assert "<td>2027-02</td><td>Awaiting release</td><td>Not yet declared</td>" in page
    assert "<td>2027-04-08</td>" in page and "<td>Not retained</td>" in page
    assert "None has an outcome" in page


def test_excluded_record_stays_on_the_page(tmp_path):
    folder = committed(tmp_path) / "ledger/2027-01-outlook"
    book = Ledger(folder / "ledger.sqlite")
    issued = book.events()[0]["event_id"]
    book.append(
        "correction",
        "invented-correction",
        {
            "issuance_id": issued,
            "target_event_id": issued,
            "action": "exclude_from_evaluation",
            "reason": "Invented reason",
        },
    )
    book.export(folder / "ledger.json")
    excluded = "<td>2027-01</td><td>Excluded</td><td>Not scored</td>"
    page = render_outputs(data=tmp_path)["ledger.html"].decode()
    assert excluded in page
    assert "<td>2026-12</td><td>Awaiting release</td><td>2027-02-10</td>" in page
    card = {
        "records": [
            {"record": "2026-12-outlook", "state": "pending", "window": None},
            {"record": "2027-01-outlook", "state": "excluded", "window": None},
        ]
    }
    (tmp_path / "ledger-scores").mkdir()
    (tmp_path / "ledger-scores/scorecard.json").write_text(json.dumps(card))
    page = render_outputs(data=tmp_path)["ledger.html"].decode()
    row = page.split(excluded)[1].split("</tr>")[0]
    assert row.endswith("<td>Not scored</td>")
    # The excluded record may have been scored before its correction.
    assert "None has an outcome" not in page
    assert "None that counts has an outcome" in page
    assert "Records that a correction excluded are listed too." in page
    score = {
        "first_release": 137.3,
        "absolute_error": 1.5,
        "same_month_last_year_absolute_error": 0.3,
    }
    card["records"][0].update(state="scored", score=score)
    (tmp_path / "ledger-scores/scorecard.json").write_text(json.dumps(card))
    page = render_outputs(data=tmp_path)["ledger.html"].decode()
    lead = page.split("<p class='lead'>")[1].split("</p>")[0]
    assert "without an outcome" not in lead
    assert "1 real record with a first release score is listed below" in lead


def test_lead_when_every_committed_record_is_scored(tmp_path):
    committed(tmp_path)
    score = {
        "first_release": 137.3,
        "absolute_error": 1.5,
        "same_month_last_year_absolute_error": 0.3,
    }
    card = {
        "records": [
            {"record": name, "state": "scored", "window": None, "score": score}
            for name in ("2026-12-outlook", "2027-01-outlook")
        ]
    }
    (tmp_path / "ledger-scores").mkdir()
    (tmp_path / "ledger-scores/scorecard.json").write_text(json.dumps(card))
    page = render_outputs(data=tmp_path)["ledger.html"].decode()
    lead = page.split("<p class='lead'>")[1].split("</p>")[0]
    assert "without an outcome" not in lead
    assert "2 real records with a first release score are listed below" in lead
