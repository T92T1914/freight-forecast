"""Each report page opens like the main page: name, one sentence, way out."""

import re

from tools import build_site

SUBPAGES = ("intervals.html", "ledger.html", "real-data.html")
LINKS = (
    ("https://github.com/T92T1914/freight-forecast", "Source on GitHub"),
    ("https://github.com/T92T1914", "More projects"),
)
LEAD = re.compile(
    r'<header class="intro"><h1>Freight Forecast</h1><p class="lead">(.*?)</p>'
)


def test_every_report_page_names_the_project_and_links_out(tmp_path, monkeypatch):
    monkeypatch.setattr(build_site, "OUT", tmp_path)
    build_site.main()
    sentence = LEAD.search((tmp_path / "index.html").read_text(encoding="utf-8"))[1]
    for name in SUBPAGES:
        page = (tmp_path / name).read_text(encoding="utf-8")
        title = re.search(r"<title>(.*?)</title>", page)[1]
        assert title.startswith("Freight Forecast | "), name
        assert title.endswith(" | Trinidy Farris"), name
        header = re.search(r'<header class="intro">(.*?)</header>', page, re.S)
        assert header, name
        assert "Freight Forecast" in header[1] and sentence in header[1], name
        nav = re.search(r"<nav[^>]*>(.*?)</nav>", page, re.S)
        assert header.start() < nav.start() < page.index("<h1"), name
        for url, label in LINKS:
            assert f'<a href="{url}">{label}</a>' in nav[1], name
