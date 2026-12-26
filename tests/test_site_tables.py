"""Months and dates on the ledger page stay on one line."""

import re

from tools import build_site


def test_ledger_tables_do_not_break_months_or_dates(tmp_path, monkeypatch):
    monkeypatch.setattr(build_site, "OUT", tmp_path)
    build_site.main()
    page = (tmp_path / "ledger.html").read_text(encoding="utf-8")
    style = (tmp_path / "style.css").read_text(encoding="utf-8")
    labels = set(re.findall(r"class='table-wrap'[^>]*aria-label='([^']+)'", page))
    assert "Committed records" in labels
    for label in labels:
        selector = f"[aria-label='{label}'] td"
        assert any(
            selector in selectors and "white-space:nowrap" in rules
            for selectors, rules in re.findall(r"([^{}]+)\{([^{}]*)\}", style)
        ), label
