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
