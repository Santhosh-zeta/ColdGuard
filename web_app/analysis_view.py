"""
Pure helpers that turn ColdGuard inputs and results into what the web app shows.

Nothing here imports Streamlit, so it is easy to unit test
(``tests/test_web_ui.py``). Science stays in ``core/``; this module only
reads its public outputs.
"""

from __future__ import annotations

import io
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import IO, Any, Dict, List, Optional, Tuple, Union
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from core.utils import parse_csv_log

# Hard limits on what the UI accepts, matching the physically plausible range
# that core.utils.validate_temperature_log and the API use.
MIN_PLAUSIBLE_C = -30.0
MAX_PLAUSIBLE_C = 60.0
MAX_READINGS = 100_000

CSV_TEMPLATE = (
    "timestamp,temperature_celsius\n"
    "2024-09-01 08:00:00,4.2\n"
    "2024-09-01 09:00:00,4.4\n"
    "2024-09-01 10:00:00,9.1\n"
    "2024-09-01 11:00:00,5.0\n"
)


# Typical next steps per decision. Kept generic on purpose: national SOPs and
# the cold-chain officer have the final word.
NEXT_STEPS: Dict[str, List[str]] = {
    "USE": [
        "Use the vials as normal and record this check in the temperature log book.",
        "Find and fix the cause of any excursion so it does not happen again.",
    ],
    "INVESTIGATE": [
        "Keep the vials in the 2–8 °C cold chain, separated and labelled “Do not use”.",
        "Check the vaccine vial monitor (VVM) on each vial; for freeze-sensitive vaccines, "
        "do the shake test.",
        "Report to your cold-chain officer with this PDF and follow their decision.",
    ],
    "DISCARD": [
        "Do not use these vials. Keep them separated and labelled until they are disposed of.",
        "Report the loss to your cold-chain officer with this PDF, as your national "
        "guidelines require.",
        "Find and fix the cause before new stock arrives.",
    ],
}


class LogInputError(ValueError):
    """A temperature log the app cannot use, with a message for the user."""

    def __init__(self, title: str, detail: str = "", hint: str = "") -> None:
        super().__init__(f"{title} {detail}".strip())
        self.title = title
        self.detail = detail
        self.hint = hint


# ---------------------------------------------------------------------------
# Input: parsing and checking
# ---------------------------------------------------------------------------


def parse_uploaded_log(
    source: Union[str, IO[bytes], IO[str]], tz: str
) -> Tuple[np.ndarray, np.ndarray]:
    """Parse a CSV log with ``core.utils.parse_csv_log`` and explain failures.

    Raises
    ------
    LogInputError
        With a short title, the parser's own detail and a hint on how to fix it.
    """
    try:
        timestamps, temperatures = parse_csv_log(source, tz=tz)
    except UnicodeDecodeError:
        raise LogInputError(
            "This file is not a text CSV.",
            "It could not be decoded as UTF-8 or Windows text.",
            "Export the log from your logger software as CSV (comma separated values).",
        ) from None
    except ValueError as exc:
        message = str(exc)
        if "column" in message.lower():
            hint = (
                "The file needs a time column (named timestamp, time or datetime) "
                "and a temperature column (any name containing 'temp')."
            )
        elif "not a number" in message.lower():
            hint = "Remove units such as '°C' from the temperature cells and keep only numbers."
        else:
            hint = "Check the file opens as a table with one reading per row."
        raise LogInputError("We could not read this temperature log.", message, hint) from None
    except Exception as exc:  # defensive: a parser bug must not show a traceback
        raise LogInputError(
            "We could not read this temperature log.",
            f"{type(exc).__name__}: {exc}",
            "Check that the file is a CSV with a timestamp and a temperature column.",
        ) from None
    return check_log(timestamps, temperatures)


def check_log(
    timestamps: Any, temperatures: Any, first_row: int = 2
) -> Tuple[np.ndarray, np.ndarray]:
    """Check a log is usable for analysis; return it as float arrays.

    Mirrors the hard checks in ``core.utils.run_analysis`` but reports them
    in words a health worker can act on, with row numbers. *first_row* is the
    number of the first reading: 2 for a CSV (the header is row 1, as in a
    spreadsheet), 1 for the manual-entry table.
    """
    ts = np.asarray(timestamps, dtype=float)
    tc = np.asarray(temperatures, dtype=float)

    if ts.size != tc.size:
        raise LogInputError("Timestamps and temperatures have different lengths.")
    if ts.size < 2:
        raise LogInputError(
            "The log needs at least 2 readings.",
            f"Found {ts.size}.",
            "Add more rows, one reading per row.",
        )
    if ts.size > MAX_READINGS:
        raise LogInputError(
            "This log is too long for the web app.",
            f"It has {ts.size:,} readings; the limit is {MAX_READINGS:,}.",
            "Split it into shorter periods, or use the CLI or API for very long logs.",
        )
    for name, values in (("time", ts), ("temperature", tc)):
        bad = np.flatnonzero(~np.isfinite(values))
        if bad.size:
            raise LogInputError(
                f"A {name} value is missing or not a number.",
                f"First problem at row {int(bad[0]) + first_row} ({bad.size} row(s) in total).",
                "Fill in or delete the empty rows and upload again.",
            )
    steps = np.diff(ts)
    bad = np.flatnonzero(steps <= 0)
    if bad.size:
        kind = "repeats" if steps[bad[0]] == 0 else "goes back in time"
        raise LogInputError(
            "Readings must be in time order with no repeated times.",
            f"The time at row {int(bad[0]) + 1 + first_row} {kind} ({bad.size} problem(s) in total).",
            "Sort the file by time and remove duplicate rows.",
        )
    out = np.flatnonzero((tc < MIN_PLAUSIBLE_C) | (tc > MAX_PLAUSIBLE_C))
    if out.size:
        raise LogInputError(
            "Some temperatures are outside -30 to 60 °C.",
            f"Row {int(out[0]) + first_row} reads {tc[out[0]]:g} °C. Is the file in Fahrenheit or "
            "does it contain an error code?",
            "ColdGuard expects degrees Celsius. Convert the column or remove the bad rows.",
        )
    return ts, tc


def summarise_log(timestamps: np.ndarray, temperatures: np.ndarray) -> Dict[str, float]:
    """Basic facts about a log for the preview."""
    ts = np.asarray(timestamps, dtype=float)
    tc = np.asarray(temperatures, dtype=float)
    steps_h = np.diff(ts) / 3600.0 if ts.size > 1 else np.array([0.0])
    return {
        "n": int(ts.size),
        "start_ts": float(ts[0]),
        "end_ts": float(ts[-1]),
        "span_hours": float((ts[-1] - ts[0]) / 3600.0),
        "median_interval_hours": float(np.median(steps_h)),
        "min_C": float(np.min(tc)),
        "max_C": float(np.max(tc)),
        "mean_C": float(np.mean(tc)),
    }


# ---------------------------------------------------------------------------
# Results: derived metrics
# ---------------------------------------------------------------------------


def _hours_beyond(a: float, b: float, dur: float, limit: float, above: bool) -> float:
    """Hours of a linear segment from *a* to *b* that lie above/below *limit*."""
    if above:
        a, b, limit = -a, -b, -limit  # reuse the "below" maths
    if a >= limit and b >= limit:
        return 0.0
    if a < limit and b < limit:
        return dur
    lo, hi = (a, b) if a < b else (b, a)
    return dur * (limit - lo) / (hi - lo)


def time_outside_range(
    timestamps: np.ndarray,
    temperatures: np.ndarray,
    low: float = 2.0,
    high: float = 8.0,
    freeze: float = 0.0,
) -> Dict[str, float]:
    """Hours spent above *high*, below *low* and below *freeze*.

    Readings are joined by straight lines (the same trapezoid assumption the
    kinetic model uses), so a crossing midway between two readings counts
    for the right share of that interval.
    """
    ts = np.asarray(timestamps, dtype=float)
    tc = np.asarray(temperatures, dtype=float)
    above = below = frozen = 0.0
    for i in range(ts.size - 1):
        dur = (ts[i + 1] - ts[i]) / 3600.0
        a, b = tc[i], tc[i + 1]
        above += _hours_beyond(a, b, dur, high, above=True)
        below += _hours_beyond(a, b, dur, low, above=False)
        frozen += _hours_beyond(a, b, dur, freeze, above=False)
    return {"above_high_h": above, "below_low_h": below, "below_freeze_h": frozen}


def format_hours(hours: Optional[float]) -> str:
    """Human-friendly duration: ``45 min``, ``3 h 20 min``, ``2.5 days``."""
    if hours is None or not np.isfinite(hours):
        return "–"
    if hours <= 0:
        return "0 h"
    minutes = int(round(hours * 60))
    if minutes < 60:
        return f"{max(minutes, 1)} min"
    if hours < 48:
        h, m = divmod(minutes, 60)
        return f"{h} h" if m == 0 else f"{h} h {m} min"
    return f"{hours / 24:.1f} days"


def temp_status(temp_c: float, low: float = 2.0, high: float = 8.0) -> str:
    """Classify one temperature against the 2-8 °C band."""
    if temp_c < 0.0:
        return "Freezing"
    if temp_c < low:
        return "Below range"
    if temp_c > high:
        return "Above range"
    return "In range"


def to_local(ts: float, tz: str) -> datetime:
    return datetime.fromtimestamp(float(ts), tz=timezone.utc).astimezone(ZoneInfo(tz))


def segments_table(segments: List[Dict[str, Any]], tz: str) -> pd.DataFrame:
    """Segment attribution as a tidy table, largest contribution first."""
    rows = []
    for seg in segments:
        rows.append(
            {
                "Start": to_local(seg["start_ts"], tz).replace(tzinfo=None),
                "End": to_local(seg["end_ts"], tz).replace(tzinfo=None),
                "Duration (h)": round(float(seg["duration_hours"]), 2),
                "Mean temp (°C)": round(float(seg["mean_temp_C"]), 2),
                "Status": temp_status(float(seg["mean_temp_C"])),
                "Share of loss (%)": round(float(seg["degradation_fraction"]) * 100.0, 3),
            }
        )
    df = pd.DataFrame(
        rows,
        columns=["Start", "End", "Duration (h)", "Mean temp (°C)", "Status", "Share of loss (%)"],
    )
    return df.sort_values("Share of loss (%)", ascending=False, kind="stable").reset_index(
        drop=True
    )


# ---------------------------------------------------------------------------
# Results: downloadable report
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RunOptions:
    """Inputs that, together with the log, fully determine a run."""

    vaccine_type: str
    initial_potency: float = 1.0
    n_mc_samples: int = 2000
    logger_accuracy_C: float = 0.5
    timezone: str = "Asia/Kolkata"
    source_label: str = ""


def build_report(
    result: Dict[str, Any],
    options: RunOptions,
    timestamps: np.ndarray,
    temperatures: np.ndarray,
    threshold: float,
) -> Dict[str, Any]:
    """The JSON report (also the input to the PDF).

    Keeps every key the earlier web app wrote, and adds the run options and
    the derived exposure metrics so a report can be audited on its own.
    """
    dec = result["decision_output"]
    posterior = result["posterior_summary"]
    exposure = time_outside_range(timestamps, temperatures)
    summary = summarise_log(timestamps, temperatures)
    return {
        "generated_at": datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z"),
        "vaccine_type": result["vaccine_type"],
        "vaccine_name": result["vaccine_name"],
        "decision": dec.decision.value,
        "confidence": dec.confidence,
        "estimated_potency_pct": dec.estimated_potency_pct,
        "ci_90": list(dec.ci_90),
        "min_potency_threshold_pct": threshold * 100.0,
        "primary_degradation_cause": dec.primary_degradation_cause,
        "natural_language_explanation": dec.natural_language_explanation,
        "audit_hash": dec.audit_hash,
        "posterior_summary": posterior,
        "mkt_C": result.get("mkt_C"),
        "point_estimate_potency": result.get("point_estimate_potency"),
        "freeze_damage_retention": result.get("freeze_damage_retention"),
        "data_quality_warnings": list(result.get("data_quality_warnings", [])),
        "freeze_events_count": len(result.get("freeze_events", [])),
        "logging_gaps_count": len(result.get("logging_gaps", [])),
        "exposure_hours": {
            "above_8C": exposure["above_high_h"],
            "below_2C": exposure["below_low_h"],
            "below_0C": exposure["below_freeze_h"],
        },
        "log": {
            "source": options.source_label,
            "timezone": options.timezone,
            "readings": summary["n"],
            "start": to_local(summary["start_ts"], options.timezone).isoformat(),
            "end": to_local(summary["end_ts"], options.timezone).isoformat(),
            "min_C": summary["min_C"],
            "max_C": summary["max_C"],
        },
        "options": {
            "initial_potency": options.initial_potency,
            "n_mc_samples": options.n_mc_samples,
            "logger_accuracy_C": options.logger_accuracy_C,
            "seed": result.get("seed"),
        },
    }


def report_json(report: Dict[str, Any]) -> str:
    return json.dumps(report, indent=2, default=float)


def segments_csv(segments: List[Dict[str, Any]], tz: str) -> str:
    """Per-segment attribution as CSV (in time order, local time)."""
    df = segments_table(segments, tz).sort_values("Start", kind="stable")
    buf = io.StringIO()
    df.to_csv(buf, index=False, date_format="%Y-%m-%d %H:%M:%S")
    return buf.getvalue()
