"""The README's file list has to keep up with the files it describes."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Files an operating system drops into a folder. They are not part of the repository.
LOCAL_FILES = {".DS_Store", "Thumbs.db", "desktop.ini"}


def _box():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    section = readme.split("### What's in the box\n", 1)[1]
    return section.split("```")[1]


def _named(folder, box):
    """Names listed under one folder heading of the list."""
    lines = box.split(f"\n{folder}", 1)[1].splitlines()[1:]
    names = []
    for line in lines:
        if line and not line.startswith(" "):
            break
        match = re.match(r"  (\S+)", line)
        if match and not line.startswith("   "):
            names.append(match.group(1))
    return names


def test_every_source_module_is_listed():
    modules = sorted(path.name for path in (ROOT / "src").glob("*.py"))
    assert sorted(_named("src/", _box())) == modules


def test_every_workflow_is_listed():
    workflows = sorted(
        path.name for path in (ROOT / ".github/workflows").glob("*.y*ml")
    )
    assert sorted(_named(".github/workflows/", _box())) == workflows


def test_every_data_folder_is_listed():
    entries = sorted(
        path.name + "/" if path.is_dir() else path.name
        for path in (ROOT / "data").iterdir()
        if path.name not in LOCAL_FILES
    )
    assert sorted(_named("data/", _box())) == entries
