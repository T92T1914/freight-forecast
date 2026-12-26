"""The retained statement of the index base that a real score cites."""

import csv
import hashlib
import json
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).resolve().parents[1]
PROOF = ROOT / "data" / "units" / "fred-tsifrght-2026-12-26"


def test_retained_page_matches_its_receipt_and_states_the_units():
    body = (PROOF / "page.html").read_bytes()
    receipt = json.loads((PROOF / "receipt.json").read_text(encoding="utf-8"))

    assert receipt["url"] == "https://fred.stlouisfed.org/series/TSIFRGHT"
    assert receipt["sha256"] == hashlib.sha256(body).hexdigest()
    assert receipt["bytes"] == len(body)
    text = body.decode("utf-8")
    assert "Index 2000=100" in text
    assert "Seasonally Adjusted" in text
    assert "Bureau of Transportation Statistics" in text


def test_retained_vintage_has_the_2000_average_at_100():
    table = ROOT / "data" / "public" / "tsifrght-alfred-vintages.csv"
    with table.open(encoding="utf-8", newline="") as handle:
        values = [
            float(row["value"])
            for row in csv.DictReader(handle)
            if row["vintage_date"] == "2026-11-01"
            and row["obs_date"].startswith("2000-")
        ]

    assert len(values) == 12
    assert abs(fmean(values) - 100) < 0.05
