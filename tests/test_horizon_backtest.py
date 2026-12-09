"""The horizon replay keeps to what each origin could have known."""

import copy
import json
import math
from fractions import Fraction
from pathlib import Path

import pandas as pd
import pytest
from scipy import stats
from scipy.special import xlogy

from src import horizon_backtest as hb
from src.vintages import first_vintage, load_vintages

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = json.loads((ROOT / "docs/horizon-protocol.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def table():
    return load_vintages()


def synthetic(count: int = 70) -> list[hb.Record]:
    """Months from 2014-09, each first released two months after it began."""
    months = pd.date_range("2014-09-01", periods=count, freq="MS")
    records = []
    for i, month in enumerate(months):
        origin = month + pd.Timedelta(days=10)
        release = (month + pd.DateOffset(months=2)) + pd.Timedelta(days=10)
        records.append(
            hb.Record(
                f"{month:%Y-%m}",
                f"{origin:%Y-%m-%d}",
                f"{release:%Y-%m-%d}",
                100.0,
                100.0 + (i % 5),
                100.0 + (i % 7),
            )
        )
    return records


# Which misses are known at an origin.


def test_a_first_release_on_the_origin_vintage_counts_and_one_day_later_does_not():
    records = synthetic()
    current = records[-1]
    same_day = hb.Record(
        records[0].month, "2014-10-01", current.origin_vintage, 1.0, 1.0, 1.0
    )
    next_day = hb.Record(records[0].month, "2014-10-01", "2099-01-01", 1.0, 1.0, 1.0)
    assert hb.published_by_origin(same_day, current)
    assert not hb.published_by_origin(next_day, current)
    assert not hb.published_by_origin(current, current)


def test_each_range_uses_sixty_known_misses_before_its_month():
    records = synthetic()
    rows = hb.replay_ranges(records, "rolling", "2020-01")
    assert rows[0]["month"] == "2020-01"
    for row in rows:
        assert len(row["calibration_months"]) == hb.WINDOW
        assert row["calibration_last"] < row["month"]
    hb.check_no_leak(rows, records)


def test_the_replay_refuses_a_window_it_cannot_fill():
    with pytest.raises(ValueError, match="fewer than 60"):
        hb.replay_ranges(synthetic(60), "rolling", "2018-12")


def test_the_fixed_method_keeps_its_first_window():
    rows = hb.replay_ranges(synthetic(), "fixed", "2020-01")
    first = rows[0]["calibration_months"]
    assert all(row["calibration_months"] == first for row in rows)
    assert all(row["alpha"] == 0.1 for row in rows)


def test_the_adaptive_level_follows_only_scored_misses_in_target_order():
    records = synthetic()
    rows = hb.replay_ranges(records, "adaptive", "2020-01")
    assert rows[0]["alpha"] == 0.1 and rows[0]["adaptive_months"] == []
    expected = hb.TARGET + hb.STEP * sum(
        hb.TARGET - int(not row["outcomes"]["first_release"]["covered"])
        for row in rows
        if row["month"] in rows[3]["adaptive_months"]
    )
    assert rows[3]["alpha"] == float(expected)
    assert rows[3]["adaptive_months"] == sorted(rows[3]["adaptive_months"])


# The leak tests.


@pytest.mark.parametrize("method", hb.METHODS)
def test_planting_a_miss_that_was_not_yet_published_fails_the_audit(method):
    records = synthetic()
    rows = hb.replay_ranges(records, method, "2020-01", known=hb.ignores_publication)
    with pytest.raises(ValueError, match="after the origin"):
        hb.check_no_leak(rows, records)


def test_planting_one_unpublished_outcome_in_the_adaptive_update_fails_the_audit():
    records = synthetic()
    rows = hb.replay_ranges(records, "adaptive", "2020-01")
    by_month = {r.month: r for r in records}
    row = copy.deepcopy(rows[5])
    late = next(
        r.month
        for r in records
        if r.month < row["month"] and r.first_release_vintage > row["origin_vintage"]
    )
    assert by_month[late].first_release_vintage > row["origin_vintage"]
    row["adaptive_months"].append(late)
    with pytest.raises(ValueError, match="adaptive update"):
        hb.check_no_leak([row], records)


def test_planting_a_target_not_before_the_month_fails_the_audit():
    records = synthetic()
    rows = hb.replay_ranges(records, "rolling", "2020-01")
    row = copy.deepcopy(rows[0])
    row["calibration_months"].append(row["month"])
    with pytest.raises(ValueError, match="calibration"):
        hb.check_no_leak([row], records)


@pytest.mark.parametrize("horizon", [1, 3])
def test_every_real_replay_passes_the_audit(table, horizon):
    last = pd.Timestamp("2025-12-01")
    for name in hb.FORECASTERS[horizon]:
        if name == "monthly_refit_ridge":
            continue
        records = hb.build_records(table, horizon, name, last)
        for method in hb.METHODS:
            rows = hb.replay_ranges(records, method, "2020-01")
            assert len(rows) == 72
            hb.check_no_leak(rows, records)
            late = hb.replay_ranges(
                records, method, "2020-01", known=hb.ignores_publication
            )
            if horizon == 3:
                # The target before this one is not yet published at its origin.
                with pytest.raises(ValueError):
                    hb.check_no_leak(late, records)
            else:
                # At one step the origin vintage is the first release of the month
                # before the target, so publication excludes nothing.
                hb.check_no_leak(late, records)
                assert [r["calibration_months"] for r in late] == [
                    r["calibration_months"] for r in rows
                ]


def test_the_three_step_forecast_is_the_last_observation_three_months_back(table):
    target = pd.Timestamp("2022-06-01")
    origin, forecast = hb.point_forecast(table, target, 3, "last_observation")
    assert origin == first_vintage(table, pd.Timestamp("2022-03-01"))
    snapshot = table.loc[
        (table["vintage_date"] == origin) & (table["obs_date"] == "2022-03-01")
    ]
    assert forecast == float(snapshot["value"].iloc[0])


def test_ridge_exists_at_one_step_only(table):
    with pytest.raises(ValueError, match="one step only"):
        hb.point_forecast(table, pd.Timestamp("2022-06-01"), 3, "monthly_refit_ridge")


def test_the_protocol_settings_match_the_code():
    assert PROTOCOL["range_methods"]["window"] == hb.WINDOW
    assert Fraction(PROTOCOL["range_methods"]["adaptive_step"]) == hb.STEP
    assert hb.Z == 1.959964
    assert tuple(PROTOCOL["forecasters"]["horizon_1"]) == hb.FORECASTERS[1]
    assert tuple(PROTOCOL["forecasters"]["horizon_3"]) == hb.FORECASTERS[3]


# The coverage tests against a worked reference.
#
# Reference: the likelihood ratios of Kupiec (1995) and Christoffersen (1998)
# written with scipy.special.xlogy and scipy.stats.chi2, a different route from
# the standard library code under test. Wilson is checked against the textbook
# value for 9 of 10 at 95 percent, 0.5958 to 0.9821.

FIXTURE = [0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0]
PRECISION = 1e-9


def reference_kupiec(count, misses, p=0.1):
    share = misses / count
    return -2 * (
        xlogy(count - misses, 1 - p)
        + xlogy(misses, p)
        - xlogy(count - misses, 1 - share)
        - xlogy(misses, share)
    )


def reference_independence(sequence):
    n = {(a, b): 0 for a in (0, 1) for b in (0, 1)}
    for pair in zip(sequence, sequence[1:], strict=False):
        n[pair] += 1
    total = sum(n.values())
    pooled = (n[0, 1] + n[1, 1]) / total
    p0 = n[0, 1] / (n[0, 0] + n[0, 1])
    p1 = n[1, 1] / (n[1, 0] + n[1, 1])
    return -2 * (
        xlogy(n[0, 0] + n[1, 0], 1 - pooled)
        + xlogy(n[0, 1] + n[1, 1], pooled)
        - xlogy(n[0, 0], 1 - p0)
        - xlogy(n[0, 1], p0)
        - xlogy(n[1, 0], 1 - p1)
        - xlogy(n[1, 1], p1)
    )


def test_kupiec_matches_the_reference_on_the_fixture():
    result = hb.kupiec(len(FIXTURE), sum(FIXTURE))
    assert result["statistic"] == pytest.approx(reference_kupiec(20, 5), abs=PRECISION)
    assert result["p_value"] == pytest.approx(
        stats.chi2.sf(reference_kupiec(20, 5), 1), abs=PRECISION
    )


def test_kupiec_is_zero_when_the_share_equals_the_target_and_defined_at_the_edges():
    assert hb.kupiec(100, 10)["statistic"] == pytest.approx(0, abs=PRECISION)
    assert hb.kupiec(100, 10)["p_value"] == pytest.approx(1, abs=PRECISION)
    none = hb.kupiec(30, 0)
    assert none["statistic"] == pytest.approx(-2 * 30 * math.log(0.9), abs=PRECISION)


def test_christoffersen_matches_the_reference_on_the_fixture():
    result = hb.christoffersen(FIXTURE)
    independence = reference_independence(FIXTURE)
    conditional = independence + reference_kupiec(20, sum(FIXTURE))
    assert result["transitions"] == [10, 4, 4, 1]
    assert result["independence_statistic"] == pytest.approx(
        independence, abs=PRECISION
    )
    assert result["independence_p_value"] == pytest.approx(
        stats.chi2.sf(independence, 1), abs=PRECISION
    )
    assert result["conditional_statistic"] == pytest.approx(conditional, abs=PRECISION)
    assert result["conditional_p_value"] == pytest.approx(
        stats.chi2.sf(conditional, 2), abs=PRECISION
    )


def test_christoffersen_is_undefined_when_a_conditioning_state_is_empty():
    assert hb.christoffersen([0] * 12)["status"] == "undefined"
    assert hb.christoffersen([1] * 12)["status"] == "undefined"


def test_wilson_matches_the_textbook_value():
    low, high = hb.wilson(9, 10)
    assert round(low, 4) == 0.5958
    assert round(high, 4) == 0.9821
    low, high = stats.binomtest(9, 10).proportion_ci(method="wilson")
    assert hb.wilson(9, 10) == pytest.approx((low, high), abs=1e-5)


# The saved replay.


@pytest.fixture(scope="module")
def report(table):
    return hb.evaluate(table, PROTOCOL)


def test_the_report_covers_every_declared_cell(report):
    assert report["months"] == 72
    for horizon, names in hb.FORECASTERS.items():
        for name in names:
            cells = report["ranges"][f"horizon_{horizon}"][name]
            assert set(cells) == set(hb.METHODS)
            for method in hb.METHODS:
                assert set(cells[method]) == set(hb.OUTCOMES)
                for outcome in hb.OUTCOMES:
                    assert cells[method][outcome]["overall"]["origins"] == 72
    assert "monthly_refit_ridge" not in report["ranges"]["horizon_3"]


def test_three_step_tests_run_on_three_offsets_of_24_origins(report):
    cell = report["ranges"]["horizon_3"]["last_observation"]["rolling"]["first_release"]
    offsets = cell["tests"]["offsets"]
    assert sorted(offsets) == ["0", "1", "2"]
    assert [offsets[k]["origins"] for k in sorted(offsets)] == [24, 24, 24]
    assert [offsets[k]["first_target"] for k in sorted(offsets)] == [
        "2020-01",
        "2020-02",
        "2020-03",
    ]
    assert "christoffersen_all" not in cell["tests"]
