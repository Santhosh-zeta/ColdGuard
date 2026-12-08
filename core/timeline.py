"""Auditable reconciliation of temperature readings from multiple loggers."""

from __future__ import annotations

import math
from typing import Any


def merge_logger_timelines(
    loggers: list[dict[str, Any]],
    custody_segments: list[dict[str, Any]] | None = None,
    conflict_threshold_C: float = 1.5,
    conflict_tolerance_seconds: float = 300.0,
    max_gap_seconds: float = 14400.0,
) -> dict[str, Any]:
    """Merge logger observations without interpolating or discarding raw data.

    Each logger contains:
        logger_id, timestamps, temperatures_C,
        optional clock_offset_seconds and role.

    Timestamps are Unix seconds. Positive clock offsets are added to
    timestamps to correct the logger clock.

    Custody segments contain start_ts, end_ts and logger_id.
    Intervals use [start_ts, end_ts) semantics.
    """
    for name, value in (
        ("conflict_threshold_C", conflict_threshold_C),
        ("conflict_tolerance_seconds", conflict_tolerance_seconds),
        ("max_gap_seconds", max_gap_seconds),
    ):
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"{name} must be finite and non-negative")

    if not loggers:
        raise ValueError("At least one logger is required")

    observations = []
    gaps = []
    seen_ids = set()

    for logger in loggers:
        logger_id = str(logger.get("logger_id", "")).strip()
        if not logger_id:
            raise ValueError("Every logger must have a logger_id")
        if logger_id in seen_ids:
            raise ValueError(f"Duplicate logger_id: {logger_id}")
        seen_ids.add(logger_id)

        timestamps = list(logger.get("timestamps", []))
        temperatures = list(logger.get("temperatures_C", []))

        if len(timestamps) != len(temperatures):
            raise ValueError(f"Logger {logger_id}: timestamp and temperature lengths differ")
        if len(timestamps) < 2:
            raise ValueError(f"Logger {logger_id}: at least two readings are required")

        offset = float(logger.get("clock_offset_seconds", 0.0))
        if not math.isfinite(offset):
            raise ValueError(f"Logger {logger_id}: invalid clock offset")

        corrected = []
        for index, (timestamp, temperature) in enumerate(zip(timestamps, temperatures)):
            timestamp = float(timestamp) + offset
            temperature = float(temperature)

            if not math.isfinite(timestamp) or not math.isfinite(temperature):
                raise ValueError(f"Logger {logger_id}: non-finite reading at index {index}")

            corrected.append((timestamp, temperature, index))

        corrected.sort(key=lambda item: item[0])

        if any(
            corrected[i][0] <= corrected[i - 1][0]
            for i in range(1, len(corrected))
        ):
            raise ValueError(f"Logger {logger_id}: duplicate corrected timestamps")

        for timestamp, temperature, source_index in corrected:
            observations.append({
                "timestamp": timestamp,
                "temperature_C": temperature,
                "logger_id": logger_id,
                "role": logger.get("role", "unknown"),
                "source_index": source_index,
                "custody_logger_id": None,
            })

        for previous, current in zip(corrected, corrected[1:]):
            duration = current[0] - previous[0]
            if duration > max_gap_seconds:
                gaps.append({
                    "logger_id": logger_id,
                    "start_ts": previous[0],
                    "end_ts": current[0],
                    "duration_seconds": duration,
                })

    segments = []
    for segment in custody_segments or []:
        start = float(segment["start_ts"])
        end = float(segment["end_ts"])
        logger_id = str(segment["logger_id"])

        if not math.isfinite(start) or not math.isfinite(end) or start >= end:
            raise ValueError("Custody segment must have finite start_ts < end_ts")
        if logger_id not in seen_ids:
            raise ValueError(f"Unknown custody logger: {logger_id}")

        segments.append({
            "start_ts": start,
            "end_ts": end,
            "logger_id": logger_id,
        })

    segments.sort(key=lambda item: item["start_ts"])
    for previous, current in zip(segments, segments[1:]):
        if current["start_ts"] < previous["end_ts"]:
            raise ValueError("Custody segments must not overlap")

    for observation in observations:
        timestamp = observation["timestamp"]
        for segment in segments:
            if segment["start_ts"] <= timestamp < segment["end_ts"]:
                observation["custody_logger_id"] = segment["logger_id"]
                break

    observations.sort(key=lambda item: (item["timestamp"], item["logger_id"]))

    conflicts = []
    for index, first in enumerate(observations):
        for second in observations[index + 1:]:
            delta_time = second["timestamp"] - first["timestamp"]
            if delta_time > conflict_tolerance_seconds:
                break
            if first["logger_id"] == second["logger_id"]:
                continue

            difference = abs(first["temperature_C"] - second["temperature_C"])
            if difference > conflict_threshold_C:
                conflicts.append({
                    "start_ts": first["timestamp"],
                    "end_ts": second["timestamp"],
                    "logger_ids": [first["logger_id"], second["logger_id"]],
                    "temperatures_C": [
                        first["temperature_C"],
                        second["temperature_C"],
                    ],
                    "difference_C": difference,
                    "applied_policy": "report_only_no_averaging",
                })

    return {
        "observations": observations,
        "custody_segments": segments,
        "logging_gaps": gaps,
        "conflicts": conflicts,
        "policy": {
            "clock_offset_applied": True,
            "interpolation": False,
            "raw_observations_preserved": True,
            "conflict_threshold_C": conflict_threshold_C,
            "conflict_tolerance_seconds": conflict_tolerance_seconds,
            "max_gap_seconds": max_gap_seconds,
        },
    }
