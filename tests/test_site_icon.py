"""Every built page names its own icon, so a browser asks for no missing file."""

import re
from urllib.parse import unquote

from tools import build_site

ICON = re.compile(r"""<link rel=["']icon["'] href="(data:image/svg\+xml,[^"]+)">""")


def test_every_built_page_links_one_obscur_icon(tmp_path, monkeypatch):
    monkeypatch.setattr(build_site, "OUT", tmp_path)
    build_site.main()
    pages = sorted(tmp_path.glob("*.html"))
    assert [page.name for page in pages] == [
        "index.html",
        "intervals.html",
        "ledger.html",
        "real-data.html",
    ]
    icons = set()
    for page in pages:
        head = page.read_text(encoding="utf-8").split("</head>", 1)[0]
        found = ICON.findall(head)
        assert len(found) == 1, page.name
        icons.update(found)
    assert len(icons) == 1
    svg = unquote(icons.pop())
    assert set(re.findall(r"#[0-9a-fA-F]{6}", svg)) == {"#000000", "#ffffff"}
