"""The release schedule parser reads one yearly BTS table or refuses it."""

from pathlib import Path

import pytest

from src import bts_release as release
from tools import capture_bts_release as command
from tools import score_fixtures as fixtures

URL = fixtures.SCHEDULE_URL
PAGE = fixtures.schedule_page(fixtures.PLANNED)
RETAINED = (
    Path(__file__).resolve().parents[1] / "data/bts-captures/2026-10/body.bin"
).read_bytes()


def test_planned_dates_are_read_in_order():
    facts = release.inspect_schedule(PAGE, URL)
    assert {row["data_period"]: row["release_date"] for row in facts["releases"]} == {
        "2026-08": "2026-10-14",
        "2026-09": "2026-11-12",
        "2026-10": "2026-12-09",
    }
    assert {row["planned_time"] for row in facts["releases"]} == {"9:00 AM"}
    assert "states no time zone" in facts["limitation"]


def test_address_without_a_year_is_read_from_the_headline():
    plain = URL.replace("-2026", "")
    assert release.schedule_url(plain)[0] is None
    assert len(release.inspect_schedule(PAGE, plain)["releases"]) == 3


@pytest.mark.parametrize(
    "url",
    [
        URL.replace("https:", "http:"),
        URL.replace("www.bts.gov", "bts.gov.evil.invalid"),
        URL + "?page=2",
        URL + "-archive",
        URL.replace("-2026", "-26"),
        fixtures.release_url("2026-09"),
        None,
    ],
)
def test_other_addresses_are_refused_before_transport(tmp_path, url):
    calls = []
    with pytest.raises(ValueError, match="unsupported official schedule URL"):
        release.capture_schedule(
            url, tmp_path / "capture", open_url=lambda *a, **k: calls.append(a)
        )
    assert not calls and (tmp_path / "capture/failed.json").exists()


@pytest.mark.parametrize(
    "old,new,message",
    [
        (b"Index 2026 Release", b"Index 2027 Release", "headline"),
        (b"<h1>Transportation", b"<h1>Passenger", "headline"),
        (b"<th>Time</th>", b"<th>Hour</th>", "missing or ambiguous"),
        (b"</body>", b"%s</body>", "missing or ambiguous"),
        (b"Thursday, November 12", b"Friday, November 12", "weekday"),
        (b"Thursday, November 12, 2026", b"To be announced", "unsupported"),
        (b"<td>September 2026</td>", b"<td>Third quarter</td>", "unsupported"),
        (b"<td>September 2026</td>", b"", "unsupported"),
        (b"<td>September 2026</td>", b"<td>November 2026</td>", "consecutive"),
        (b"Thursday, November 12", b"Tuesday, October 13", "consecutive"),
        (b"Wednesday, October 14", b"Monday, August 31", "before its month ended"),
        (b"</html>", b"", "incomplete"),
    ],
)
def test_unsupported_schedules_are_refused(old, new, message):
    assert old in PAGE
    table = PAGE[PAGE.index(b"<table>") : PAGE.index(b"</table>") + 8]
    changed = PAGE.replace(old, new.replace(b"%s", table))
    with pytest.raises(ValueError, match=message):
        release.inspect_schedule(changed, URL)


def test_saved_schedule_is_checked_against_its_bytes(tmp_path):
    folder = tmp_path / "schedule"
    receipt = fixtures.capture_plan(folder, fixtures.PLANNED, fixtures.ON_TIME)
    saved, facts = release.load_schedule(folder)
    assert saved == receipt and facts == release.inspect_schedule(PAGE, URL)
    assert sorted(path.name for path in folder.iterdir()) == [
        "body.bin",
        "capture.json",
        "schedule.json",
    ]
    (folder / "body.bin").write_bytes(PAGE.replace(b"9:00", b"8:00"))
    with pytest.raises(ValueError, match="schedule bytes do not match"):
        release.load_schedule(folder)


def test_a_schedule_is_never_loaded_as_a_bulletin(tmp_path):
    folder = tmp_path / "schedule"
    fixtures.capture_plan(folder, fixtures.PLANNED, fixtures.ON_TIME)
    with pytest.raises(ValueError, match="unsupported official bulletin URL"):
        release.load_capture(folder)


def test_command_passes_the_schedule_address_and_folder_on(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(
        command,
        "capture_schedule",
        lambda *arguments: seen.append(arguments) or {"status": "captured"},
    )
    output = tmp_path / "new"
    assert not command.main(["capture-schedule", "--url", URL, "--output", str(output)])
    assert seen == [(URL, output)]


def test_linked_releases_are_read_from_relative_and_full_addresses():
    # The retained October 2026 page links to the two bulletins before it.
    assert release.linked_releases(RETAINED) == ["2026-08", "2026-09"]
    assert release.linked_releases(PAGE) == []


def test_standing_sentence_is_the_only_wording_left_out():
    assert release.STANDING_SENTENCE.encode() in RETAINED
    found = release.correction_wording(RETAINED)
    assert len(found) == len(set(found)) == 4
    assert any("138.1 from 135.8" in phrase for phrase in found)
    assert not any("inputs to the statistics" in phrase for phrase in found)


@pytest.mark.parametrize(
    "note",
    [
        "Corrected November 13",
        "Correcting the September value.",
        "Erratum",
        "This release was reissued.",
        "Re-released",
        "Revised November 19, 2026.",
        "Updated on November 19, 2026 with a new September value.",
        "This release replaces the release of November 12, 2026.",
        "Supersedes the earlier bulletin",
        "Amended",
        "Withdrawn",
        "Retracted",
        "An earlier version of this release misstated the September index.",
        "The September index was restated on November 19, 2026.",
        "Modified November 19, 2026.",
        "An error in the September index has been fixed.",
    ],
)
def test_wording_that_could_be_a_notice_is_found_whole(note):
    apart = "word " * 40
    page = f"<html><p>{apart}</p><p>{note}</p><p>{apart}</p></html>".encode()
    (found,) = release.correction_wording(page)
    assert note in found


@pytest.mark.parametrize("gap", range(60, 100))
def test_a_notice_is_never_cut_by_the_phrase_before_it(gap):
    page = f"<html><p>Revisions {'x' * gap} This page was corrected.</p></html>"
    found = release.correction_wording(page.encode())
    assert any("This page was corrected." in phrase for phrase in found)
