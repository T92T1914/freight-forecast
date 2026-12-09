"""The horizon protocol is declared before any result and names its fixed rules."""

import json
from pathlib import Path

PROTOCOL = Path(__file__).resolve().parents[1] / "docs/horizon-protocol.json"


def load() -> dict:
    return json.loads(PROTOCOL.read_text(encoding="utf-8"))


def test_protocol_declares_series_origins_and_horizons():
    protocol = load()
    assert protocol["id"] == "bts-freight-tsi-horizon-v1"
    assert protocol["series"] == "TSIFRGHT"
    assert protocol["origins"]["first_target"] == "2020-01"
    assert protocol["origins"]["last_target"] == "2025-12"
    assert protocol["origins"]["horizons"] == [1, 3]
    assert protocol["declared_utc"].startswith("2026-12-09")


def test_ridge_stays_at_one_step_only():
    forecasters = load()["forecasters"]
    assert forecasters["horizon_1"] == [
        "monthly_refit_ridge",
        "last_observation",
        "seasonal_naive",
    ]
    assert forecasters["horizon_3"] == ["last_observation", "seasonal_naive"]


def test_outcomes_and_range_methods_keep_the_merged_settings():
    protocol = load()
    assert protocol["outcome_policies"] == ["first_release", "latest_available"]
    methods = protocol["range_methods"]
    assert methods["names"] == ["fixed", "rolling", "adaptive"]
    assert methods["window"] == 60
    assert methods["adaptive_step"] == "0.005"
    assert methods["level"].startswith("0.9")


def test_a_miss_calibrates_only_when_its_first_release_was_published():
    miss_rule = load()["miss_rule"]
    assert (
        "first release vintage is dated on or before" in miss_rule["known_at_an_origin"]
    )
    assert "Only first releases" in miss_rule["calibration_uses"]


def test_metrics_and_tests_are_named_with_their_scope():
    tests = load()["metrics"]["tests"]
    assert "miss probability of 0.1" in tests["kupiec"]
    assert "one degree of freedom" in tests["kupiec"]
    assert "non overlapping origins" in tests["christoffersen"]
    assert "three offsets" in tests["christoffersen"]
    assert "24 origins each" in tests["christoffersen"]
    assert load()["origins"]["count_per_horizon"] == 72
    assert "math.erfc" in tests["p_values"]
    range_metrics = " ".join(load()["metrics"]["range"])
    assert "Wilson" in range_metrics
    assert "Winkler interval score" in range_metrics


def test_no_result_exists_before_the_declaration():
    protocol = load()
    assert "no three step real time error" in protocol["data_access_disclosure"]
    assert "fails when one such miss is planted" in protocol["leak_rule"]
    assert "not yet published" in protocol["leak_rule"]
    assert (
        "no result is read before this file is merged" in protocol["nothing_is_tuned"]
    )
