"""Tests for temperature-log parsing, validation, and gap detection."""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

from core.utils import detect_logging_gaps, parse_json_log, validate_temperature_log


def test_parse_json_log_converts_valid_data():
    data = {
        "timestamps": [0, 3600],
        "temperatures_C": [4.5, 5.0],
    }

    timestamps, temperatures = parse_json_log(data)

    assert timestamps == pytest.approx(np.array([0.0, 3600.0]))
    assert temperatures == pytest.approx(np.array([4.5, 5.0]))


@pytest.mark.parametrize(
    "data",
    [
        {"temperatures_C": [4.5]},
        {"timestamps": [0]},
    ],
    ids=["timestamps", "temperatures"],
)
def test_parse_json_log_rejects_missing_keys(data):
    with pytest.raises(ValueError, match="timestamps.*temperatures_C"):
        parse_json_log(data)


@pytest.mark.xfail(
    reason="Validation for mismatched timestamp and temperature lengths is not implemented yet"
)
def test_parse_json_log_returns_mismatched_array_lengths():
    data = {
        "timestamps": [0, 3600],
        "temperatures_C": [4.5],
    }

    with pytest.raises(ValueError):
        parse_json_log(data)


def test_validate_temperature_log_warns_for_fewer_than_two_points():
    warnings = validate_temperature_log(np.array([0.0]), np.array([5.0]))

    assert warnings == ["Temperature log has fewer than 2 data points."]


def test_validate_temperature_log_warns_for_non_increasing_timestamps():
    warnings = validate_temperature_log(
        np.array([0.0, 0.0]), np.array([5.0, 5.0])
    )

    assert "Timestamps are not strictly increasing." in warnings


def test_validate_temperature_log_warns_for_out_of_range_temperatures():
    warnings = validate_temperature_log(
        np.array([0.0, 3600.0]), np.array([-31.0, 61.0])
    )

    assert any("outside expected range" in warning for warning in warnings)


def test_validate_temperature_log_warns_for_logging_gap():
    warnings = validate_temperature_log(
        np.array([0.0, 5 * 3600.0]), np.array([5.0, 5.0])
    )

    assert any("Logging gap of 5.0 h detected" in warning for warning in warnings)


def test_detect_logging_gaps_returns_empty_when_no_gap():
    timestamps = np.array([0.0, 3600.0, 2 * 3600.0])

    assert detect_logging_gaps(timestamps) == []


def test_detect_logging_gaps_returns_gap_details():
    timestamps = np.array([0.0, 3600.0, 6 * 3600.0])

    gaps = detect_logging_gaps(timestamps)

    assert len(gaps) == 1
    assert gaps[0]["index_before"] == 1
    assert gaps[0]["index_after"] == 2
    assert gaps[0]["duration_hours"] == pytest.approx(5.0)


def test_detect_logging_gaps_ignores_gap_equal_to_threshold():
    timestamps = np.array([0.0, 4 * 3600.0])

    assert detect_logging_gaps(timestamps) == []


def test_detect_logging_gaps_uses_custom_max_gap():
    timestamps = np.array([0.0, 3 * 3600.0])

    gaps = detect_logging_gaps(timestamps, max_gap_hours=2.0)

    assert len(gaps) == 1
    assert gaps[0]["index_before"] == 0
    assert gaps[0]["index_after"] == 1
    assert gaps[0]["duration_hours"] == pytest.approx(3.0)


def test_parse_json_log_naive_strings_ignore_host_timezone(monkeypatch):
    # Naive ISO strings used to be read in the host's local time, so the same
    # JSON log gave different timestamps on different machines.
    import time
    from datetime import datetime
    from zoneinfo import ZoneInfo

    data = {
        "timestamps": ["2024-07-01T08:00:00", "2024-07-01T09:00:00"],
        "temperatures_C": [5.0, 5.5],
    }
    results = []
    try:
        for host_tz in ("UTC", "America/New_York"):
            monkeypatch.setenv("TZ", host_tz)
            if hasattr(time, "tzset"):
                time.tzset()
            results.append(parse_json_log(data)[0])
    finally:
        monkeypatch.undo()
        if hasattr(time, "tzset"):
            time.tzset()

    expected = datetime(2024, 7, 1, 8, 0, tzinfo=ZoneInfo("Asia/Kolkata")).timestamp()
    assert np.allclose(results[0], results[1])
    assert results[0][0] == pytest.approx(expected)

    ts_ny, _ = parse_json_log(data, tz="America/New_York")
    assert ts_ny[0] == pytest.approx(
        datetime(2024, 7, 1, 8, 0, tzinfo=ZoneInfo("America/New_York")).timestamp()
    )


@pytest.mark.parametrize("kwargs, match", [
    ({"n_mc_samples": 0}, "n_mc_samples"),       # used to raise IndexError
    ({"n_mc_samples": 1}, "n_mc_samples"),       # used to give a NaN std
    ({"n_mc_samples": 2.5}, "n_mc_samples"),
    ({"initial_potency": float("nan")}, "initial_potency"),  # used to give NaN potency
    ({"initial_potency": 1.5}, "initial_potency"),  # posterior was silently clipped to 100%
    ({"initial_potency": -0.1}, "initial_potency"),
    ({"logger_accuracy_C": float("nan")}, "logger_accuracy_C"),  # used to give NaN potency
    ({"logger_accuracy_C": -1.0}, "logger_accuracy_C"),  # used to raise "scale < 0"
])
def test_run_analysis_rejects_invalid_settings(kwargs, match):
    from core.utils import run_analysis

    with pytest.raises(ValueError, match=match):
        run_analysis("DPT", [0.0, 3600.0], [5.0, 6.0], **kwargs)


def test_run_analysis_derived_seed_ignores_numpy_scalar_types():
    # The input-derived seed used repr() of the raw settings, and NumPy 2 reprs
    # scalars as "np.float64(1.0)", so the same log could get a different seed.
    from core.utils import run_analysis

    ts, tc = [0.0, 3600.0, 7200.0], [5.0, 6.0, 5.5]
    plain = run_analysis("DPT", ts, tc, initial_potency=1.0, n_mc_samples=200)
    numpy_typed = run_analysis(
        "DPT", ts, tc,
        initial_potency=np.float64(1.0),
        n_mc_samples=np.int64(200),
        logger_accuracy_C=np.float64(0.5),
    )
    assert plain["seed"] == numpy_typed["seed"]
    assert plain["decision_output"].audit_hash == numpy_typed["decision_output"].audit_hash
