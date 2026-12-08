import pytest

from core.timeline import merge_logger_timelines


def logger(logger_id, timestamps, temperatures, **kwargs):
    return {
        "logger_id": logger_id,
        "timestamps": timestamps,
        "temperatures_C": temperatures,
        **kwargs,
    }


def test_merges_multiple_loggers_in_timestamp_order():
    result = merge_logger_timelines([
        logger("fridge", [0, 120], [5, 6]),
        logger("carrier", [60, 180], [7, 8]),
    ])
    assert [x["timestamp"] for x in result["observations"]] == [0, 60, 120, 180]
    assert len(result["observations"]) == 4


def test_applies_clock_offset():
    result = merge_logger_timelines([
        logger("fridge", [0, 3600], [5, 5], clock_offset_seconds=60),
    ])
    assert result["observations"][0]["timestamp"] == 60
    assert result["observations"][1]["timestamp"] == 3660


def test_reports_conflicting_overlapping_readings():
    result = merge_logger_timelines([
        logger("fridge", [0, 3600], [5, 5]),
        logger("carrier", [30, 3630], [9, 5]),
    ])
    assert len(result["conflicts"]) == 1
    assert result["conflicts"][0]["difference_C"] == 4
    assert result["conflicts"][0]["applied_policy"] == "report_only_no_averaging"


def test_preserves_readings_without_interpolation():
    result = merge_logger_timelines([
        logger("fridge", [0, 3600], [5, 7]),
    ])
    assert len(result["observations"]) == 2
    assert result["policy"]["interpolation"] is False


def test_detects_logging_gaps():
    result = merge_logger_timelines([
        logger("fridge", [0, 20000], [5, 6]),
    ])
    assert len(result["logging_gaps"]) == 1
    assert result["logging_gaps"][0]["duration_seconds"] == 20000


def test_assigns_custody_segments():
    result = merge_logger_timelines(
        [
            logger("fridge", [0, 100], [5, 5]),
            logger("carrier", [200, 300], [7, 7]),
        ],
        custody_segments=[
            {"start_ts": 0, "end_ts": 150, "logger_id": "fridge"},
            {"start_ts": 150, "end_ts": 350, "logger_id": "carrier"},
        ],
    )
    assert result["observations"][0]["custody_logger_id"] == "fridge"
    assert result["observations"][2]["custody_logger_id"] == "carrier"


def test_rejects_duplicate_logger_ids():
    with pytest.raises(ValueError, match="Duplicate logger_id"):
        merge_logger_timelines([
            logger("fridge", [0, 10], [5, 5]),
            logger("fridge", [20, 30], [5, 5]),
        ])


def test_rejects_invalid_timestamps():
    with pytest.raises(ValueError, match="duplicate corrected timestamps"):
        merge_logger_timelines([
            logger("fridge", [0, 0], [5, 6]),
        ])


def test_rejects_unknown_custody_logger():
    with pytest.raises(ValueError, match="Unknown custody logger"):
        merge_logger_timelines(
            [logger("fridge", [0, 10], [5, 5])],
            [{"start_ts": 0, "end_ts": 20, "logger_id": "carrier"}],
        )


def test_rejects_overlapping_custody_segments():
    with pytest.raises(ValueError, match="must not overlap"):
        merge_logger_timelines(
            [
                logger("fridge", [0, 10], [5, 5]),
                logger("carrier", [20, 30], [6, 6]),
            ],
            [
                {"start_ts": 0, "end_ts": 20, "logger_id": "fridge"},
                {"start_ts": 15, "end_ts": 30, "logger_id": "carrier"},
            ],
        )

def test_preserves_original_source_index_after_sorting():
    result = merge_logger_timelines([
        {
            "logger_id": "fridge",
            "timestamps": [20, 10],
            "temperatures_C": [6, 5],
        }
    ])

    assert [item["source_index"] for item in result["observations"]] == [1, 0]
