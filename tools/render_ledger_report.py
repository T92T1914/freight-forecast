"""Render a saved ledger view with the existing report appearance adapter."""

import html
import json
from pathlib import Path

try:
    from .presentation import ROOT, appearance_control
except ImportError:
    from presentation import ROOT, appearance_control

# BTS 2027 release dates declared in docs/prospective-ledger.md, by target month.
FIRST_SCORABLE = {"2026-12": "2027-02-10", "2027-01": "2027-03-10"}


def _committed_records():
    """Real records committed under data/ledger that hold no outcome."""
    records = []
    for path in sorted((ROOT / "data/ledger").glob("*/ledger.json")):
        for row in json.loads(path.read_bytes())["rows"]:
            issued = row["issuance"]
            if (
                issued["evidence_kind"] == "real_issuance"
                and row["status"] == "unobserved"
            ):
                records.append(issued)
    return records


def _committed_table(records, escape):
    body = "".join(
        "<tr>"
        + "".join(
            f"<td>{escape(item)}</td>"
            for item in (
                issued["target_month"],
                "Awaiting release",
                FIRST_SCORABLE.get(issued["target_month"], "Not yet declared"),
                issued["prediction"],
                issued["seasonal_naive"],
                issued["issued_at"],
            )
        )
        + "</tr>"
        for issued in records
    )
    return (
        "<p>These records are committed in the repository under "
        "<code translate='no'>data/ledger/</code>. None has an outcome, so no "
        "prospective accuracy is established. They are not part of the download "
        "below. Index points, 2000 average equal to 100.</p>"
        "<div class='table-wrap' tabindex='0' role='region' "
        "aria-label='Committed records'>"
        "<table><caption>Committed real records</caption><thead><tr>"
        "<th scope='col'>Target</th><th scope='col'>Status</th>"
        "<th scope='col'>Scheduled first score</th><th scope='col'>Prediction</th>"
        "<th scope='col'>Same month last year</th><th scope='col'>Issued</th>"
        "</tr></thead><tbody>" + body + "</tbody></table></div>"
    )


def render_outputs(path: Path | None = None):
    path = path or ROOT / "docs/ledger-fixture.json"
    raw = path.read_bytes()
    result = json.loads(raw)
    if result.get("schema_version") != 1 or result.get("outcome_policy") not in (
        "first_release",
        "latest_available",
    ):
        raise ValueError("unsupported saved ledger view")
    escape = lambda value: html.escape(str(value))  # noqa: E731
    kinds = [row["issuance"]["evidence_kind"] for row in result["rows"]]
    counts = {
        kind: kinds.count(kind)
        for kind in ("real_issuance", "retrospective_replay", "synthetic_fixture")
    }
    if len(kinds) != sum(counts.values()):
        raise ValueError("unknown evidence kind in saved ledger view")
    committed = _committed_records()
    sections = []
    for kind, title in (
        ("real_issuance", "Real issued predictions"),
        ("retrospective_replay", "Retrospective replays"),
        ("synthetic_fixture", "Synthetic workflow fixtures"),
    ):
        rows = [
            row for row in result["rows"] if row["issuance"]["evidence_kind"] == kind
        ]
        body = []
        for row in rows:
            issued = row["issuance"]
            outcome = row["outcome"]
            value = (
                "Unavailable" if outcome is None else str(outcome["payload"]["value"])
            )
            timing = (
                "Observed availability only"
                if "availability_receipt" in issued["source"]
                else "Exact publication receipt"
                if issued["source"]["publication_verified"]
                else "Unverified or fixture timing"
            )
            body.append(
                "<tr>"
                + "".join(
                    f"<td>{escape(item)}</td>"
                    for item in (
                        issued["target_month"],
                        issued["vintage"]["available_through"],
                        issued["horizon"],
                        issued["classification"].replace("_", " "),
                        row["status"].replace("_", " "),
                        issued["prediction"],
                        value,
                        issued["last_observation"],
                        issued["seasonal_naive"],
                        issued["issued_at"],
                        timing,
                    )
                )
                + "</tr>"
            )
        empty = (
            "<p>No records in this category. "
            "No prospective accuracy is established.</p>"
        )
        table = (
            "<p>Index points, 2000 average equal to 100. Unavailable is not zero.</p>"
            "<div class='table-wrap' tabindex='0' role='region' "
            "aria-label='Ledger table'>"
            "<table><caption>Saved issuances</caption><thead><tr>"
            "<th scope='col'>Target</th><th scope='col'>Available through</th>"
            "<th scope='col'>Observation steps</th><th scope='col'>Product</th>"
            "<th scope='col'>Status</th><th scope='col'>Prediction</th>"
            "<th scope='col'>Selected outcome</th><th scope='col'>Last observation</th>"
            "<th scope='col'>Seasonal baseline</th><th scope='col'>Issued</th>"
            "<th scope='col'>Input timing evidence</th>"
            "</tr></thead><tbody>" + "".join(body) + "</tbody></table></div>"
        )
        content = table if rows else empty
        if kind == "real_issuance" and not rows and committed:
            content = _committed_table(committed, escape)
        sections.append(
            f"<section class='panel' id='{kind}'><h2>{title}</h2>"
            + content
            + "</section>"
        )
    cohorts = []
    corrections = [event for event in result["events"] if event["kind"] == "correction"]
    correction_list = "".join(
        f"<li>{escape(event['payload']['reason'])}. Excluded event "
        "<code translate='no'>"
        f"{escape(event['payload']['target_event_id'])}</code>.</li>"
        for event in corrections
    )
    for cohort in result["cohorts"]:
        mae = {
            method: "Not scored" if value is None else value
            for method, value in cohort["mae"].items()
        }
        cohorts.append(
            f"<li>{escape(cohort['evidence_kind'])}, "
            f"{escape(cohort['classification'])}: "
            f"{cohort['scored_targets']} scored target(s). Prediction MAE "
            f"{escape(mae['prediction'])}, last observation "
            f"{escape(mae['last_observation'])}, "
            f"seasonal baseline {escape(mae['seasonal_naive'])}. "
            f"Policy <code translate='no'>{escape(cohort['policy_id'])}</code>.</li>"
        )
    outside = (
        "Real records committed in the repository without an outcome are listed "
        "below and are not counted in that saved view. "
        if committed and not counts["real_issuance"]
        else ""
    )
    page = (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        "<title>Freight Forecast | Issuance ledger</title>"
        "<link rel='icon' href=\"data:image/svg+xml,"
        "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E"
        "%3Crect width='32' height='32' rx='6' fill='%23000000'/%3E"
        "%3Cpath d='M4 23l7-9 5 5 6-11 6 10' fill='none' "
        "stroke='%23ffffff' stroke-width='3'/%3E%3C/svg%3E\">"
        "<script src='appearance.js'></script>"
        "<link rel='stylesheet' href='appearance.css'>"
        "<link rel='stylesheet' href='style.css'></head>"
        "<body data-project='freight-forecast'>"
        "<a class='skip' href='#main'>Skip to ledger</a><div class='wrap'><nav>"
        "<a href='index.html'>Forecast project</a>"
        "<a href='real-data.html'>Retained BTS evaluation</a>"
        + appearance_control()
        + "</nav><main id='main'><h1>Prospective issuance ledger</h1>"
        "<p class='lead'>The ledger retains issued values, "
        "later observations and corrections. "
        f"This saved view contains {counts['real_issuance']} real issued predictions, "
        f"{counts['retrospective_replay']} retrospective replays and "
        f"{counts['synthetic_fixture']} synthetic workflow fixtures. "
        f"{outside}"
        "Missing outcomes establish no prospective forecasting accuracy.</p>"
        "<p>Future forecasts, elapsed-period nowcasts and retrospective replays "
        "have separate classifications. Latest revised BTS values are not "
        "historical first releases. An availability capture establishes that "
        "input bytes were available by capture completion, not their exact first "
        "publication time.</p>"
        + "".join(sections)
        + "<p class='fine muted'>Scroll each table to see every column and the "
        "full issuance clock. The download retains the complete identities and "
        "source clocks of the saved view.</p>"
        + "<section class='panel'><h2>Evaluation boundary</h2>"
        "<p>Outcome policy: <code translate='no'>"
        f"{escape(result['outcome_policy'])}</code>. "
        f"Issuance policy: {escape(result['issuance_policy'])}. "
        "Revisions are not extra forecasts. "
        "Metrics stay separate by product and policy.</p><ul>"
        + "".join(cohorts)
        + "</ul><p>"
        + (
            "Synthetic errors above only exercise the workflow. "
            if counts["synthetic_fixture"]
            else ""
        )
        + "Excluded and missing outcomes remain visible. "
        "The original BTS study in which "
        "last observation beat the fitted model is unchanged.</p></section>"
        + f"<details><summary>Corrections retained: {len(corrections)}</summary>"
        "<p>Exclusion changes evaluation while keeping the original record.</p><ul>"
        + correction_list
        + "</ul></details>"
        "<p><a href='ledger.json'>Download event history, "
        "identities and vintages</a> | "
        "<a href='https://github.com/T92T1914/freight-forecast/blob/main/docs/prospective-ledger.md'>"
        "Run the local workflow and inspect its contract</a></p>"
        "<p class='fine muted'>Local timestamps and hashes identify records. "
        "They do not provide "
        "independent timestamping or make a local database tamper-proof. "
        "The page uses installed Inter when available, with a system fallback.</p>"
        "</main></div></body></html>"
    )
    return {"ledger.html": page.encode(), "ledger.json": raw}
