"""The horizon report carries the saved results unchanged."""

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPORT = (ROOT / "docs/horizon-evaluation.md").read_text(encoding="utf-8")
PROSE = " ".join(REPORT.split())
RESULTS = json.loads((ROOT / "docs/horizon-results.json").read_text(encoding="utf-8"))
REVISED = json.loads((ROOT / "docs/interval-results.json").read_text(encoding="utf-8"))
PROTOCOL_PATH = ROOT / "docs/horizon-protocol.json"


@pytest.fixture(scope="module")
def tables():
    spec = importlib.util.spec_from_file_location(
        "render_horizon_tables", ROOT / "tools/render_horizon_tables.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.render(RESULTS, REVISED)


def test_every_table_is_printed_from_the_saved_results(tables):
    assert set(tables) == {
        "point",
        "range_1",
        "range_3",
        "tests_1",
        "tests_3",
        "revised",
    }
    for name, text in tables.items():
        assert text in REPORT, name


def test_the_saved_results_name_the_declared_protocol():
    protocol = json.loads(PROTOCOL_PATH.read_text(encoding="utf-8"))
    assert RESULTS["protocol_id"] == protocol["id"]
    assert RESULTS["months"] == 72
    assert RESULTS["warm_up_first_target"] == "2014-09"


def test_the_numbers_quoted_in_the_prose_match_the_results():
    point = RESULTS["point"]
    h3 = point["horizon_3"]["last_observation"]["first_release"]
    h1 = point["horizon_1"]["last_observation"]["first_release"]
    assert (
        f"{h3['mae']:.3f} index points against first releases, against {h1['mae']:.3f}"
        in PROSE
    )
    for year in sorted(h3["by_year"]):
        assert f"{h3['by_year'][year]:.3f}" in PROSE
    ranges = RESULTS["ranges"]["horizon_3"]["last_observation"]
    held = [
        ranges[m]["first_release"]["overall"]["covered"]
        for m in ("fixed", "rolling", "adaptive")
    ]
    assert held == [62, 65, 66]
    assert "held in 62, 65 and 66 of 72 months" in PROSE


def test_the_other_figures_in_the_prose_match_the_results():
    from collections import Counter
    from statistics import mean

    import pandas as pd

    rows = RESULTS["intervals"]["horizon_3"]["last_observation"]["rolling"]
    lag = Counter(
        (pd.Period(r["month"]) - pd.Period(r["calibration_last"])).n for r in rows
    )
    assert dict(lag) == {3: 64, 2: 8}
    assert "on 64 origins and two months before on 8" in PROSE
    alphas = [
        row["alpha"]
        for horizon in RESULTS["intervals"].values()
        for forecaster in horizon.values()
        for row in forecaster["adaptive"]
    ]
    assert (min(alphas), max(alphas)) == (0.0785, 0.1105)
    assert "between 0.0785 and 0.1105" in PROSE
    h1 = RESULTS["point"]["horizon_1"]["last_observation"]["first_release"]["by_year"]
    for year in h1:
        assert f"{h1[year]:.3f}" in PROSE
    forecasts = RESULTS["forecasts"]["horizon_3"]["last_observation"]
    assert f"{mean(f['first_release'] for f in forecasts):.1f}" in PROSE
    largest = max(abs(f["forecast"] - f["first_release"]) for f in forecasts)
    assert f"{largest:.1f} points" in PROSE


def test_no_range_is_unbounded_and_none_leaks():
    for horizon in RESULTS["intervals"].values():
        for forecaster in horizon.values():
            for rows in forecaster.values():
                assert all(row["status"] == "finite" for row in rows)
                assert all(row["calibration_last"] < row["month"] for row in rows)


def test_the_report_uses_no_em_or_en_dash():
    assert "—" not in REPORT
    assert "–" not in REPORT
