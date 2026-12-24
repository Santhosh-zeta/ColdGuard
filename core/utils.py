"""
I/O utilities and the top-level pipeline runner for ColdGuard.
"""

from __future__ import annotations

import hashlib
import io
import math
import operator
import warnings
from pathlib import Path
from typing import IO, Any, Dict, List, Optional, Tuple, TypedDict, Union
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import numpy as np
import pandas as pd
from dateutil import parser as dtparser

from .arrhenius import (
    compute_potency,
    compute_segment_attribution,
    compute_mkt,
    mkt_potency_estimate,
    compute_freeze_damage_fraction,
)
from .bayesian import monte_carlo_potency_distribution, compute_posterior_summary
from .decision import DecisionOutput, make_decision
from .vaccine_params import FREEZE_THRESHOLD_C, VACCINE_DB


class AnalysisResult(TypedDict):
    vaccine_type: str
    vaccine_name: str
    data_quality_warnings: List[str]
    freeze_events: List[Dict[str, Any]]
    logging_gaps: List[Dict[str, Any]]
    point_estimate_potency: float
    freeze_damage_retention: float
    mkt_C: float
    mkt_potency_estimate: float
    segment_attribution: List[Dict[str, Any]]
    posterior_summary: Dict[str, Any]
    decision_output: DecisionOutput
    potency_samples: np.ndarray
    seed: Optional[int]


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

_CANDIDATE_DELIMITERS = (",", ";", "\t", "|")


def _read_text(source: Union[str, Path, IO]) -> Tuple[str, str]:
    """Return ``(text, label)`` for a path or an open file-like object.

    Decodes UTF-8 (a leading BOM is dropped); falls back to cp1252, which
    spreadsheet exports from Windows tools often use.
    """
    if hasattr(source, "read"):
        raw = source.read()
        label = "<input>"
    else:
        raw = Path(source).read_bytes()
        label = str(source)
    if isinstance(raw, bytes):
        try:
            raw = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            raw = raw.decode("cp1252", errors="replace")
    elif raw.startswith("\ufeff"):
        raw = raw[1:]
    return raw, label


def _detect_delimiter(text: str) -> str:
    """Pick the delimiter from the header line (names never contain decimals).

    Using the header avoids the classic trap of a ``;``-separated file with
    decimal commas, where commas also occur in every data row.
    """
    header = next((ln for ln in text.splitlines() if ln.strip()), "")
    counts = {d: header.count(d) for d in _CANDIDATE_DELIMITERS}
    best = max(_CANDIDATE_DELIMITERS, key=lambda d: counts[d])
    return best if counts[best] > 0 else ","


def parse_timezone(tz: str) -> ZoneInfo:
    """Resolve an IANA timezone name or raise a clear ``ValueError``."""
    try:
        return ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError, TypeError, OSError) as exc:
        # OSError: e.g. a key too long for the filesystem ("File name too
        # long"), whose message would also expose the tzdata install path.
        raise ValueError(f"Unknown timezone {tz!r}") from exc


def _parse_csv_timestamp(raw: Any, zone: ZoneInfo, after: Optional[float] = None) -> float:
    dt = dtparser.parse(str(raw))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=zone)
        if after is not None and dt.timestamp() <= after:
            # A naive wall-clock time inside a DST fall-back hour occurs twice.
            # When the first reading would not move forward, the logger has
            # entered the repeated hour, so take the second occurrence.
            later = dt.replace(fold=1)
            if later.timestamp() > after:
                dt = later
    return dt.timestamp()


def parse_csv_log(
    filepath: Union[str, Path, IO], tz: str = "Asia/Kolkata"
) -> Tuple[np.ndarray, np.ndarray]:
    """Parse a temperature log CSV (a path or an open text/binary file object).

    Expected columns: ``timestamp`` (ISO-8601 or Unix) and a temperature column
    (``temperature_celsius``, or any column name containing ``temp``).
    If the selected header indicates Fahrenheit (e.g. ``temp_f``, ``Temp (F)``,
    ``temperature_degF``, ``temperature_fahrenheit`` or a header containing ``°F``),
    readings are converted to Celsius with one UserWarning per file.

    Parameters
    ----------
    filepath : str, Path, or file-like object
        CSV path or open text/binary stream.
    tz : str, default ``"Asia/Kolkata"``
        IANA timezone used to interpret naive timestamps. Timestamps with an
        explicit UTC offset (such as ``Z`` or ``+05:30``) keep their offset.

    Handles the common export variants automatically:

    - delimiter: comma, semicolon, tab or pipe (detected from the header line)
    - decimal separator: dot or comma (``5,2``)
    - UTF-8 byte-order mark, and Windows (cp1252) encoding

    Returns
    -------
    timestamps : np.ndarray
        Unix timestamps in seconds (float64).
    temperatures_C : np.ndarray
        Temperature readings in °C (float64).

    Raises
    ------
    ValueError
        If the file cannot be parsed or *tz* is not a valid IANA timezone.
        Messages name the columns that were found or the offending row, so
        the user can fix the file.
    """
    parse_timezone(tz)
    text, label = _read_text(filepath)
    return parse_csv_text(text, tz=tz, label=label)


def parse_csv_text(
    text: str, tz: str = "Asia/Kolkata", label: str = "<input>"
) -> Tuple[np.ndarray, np.ndarray]:
    """Parse temperature-log CSV *text* (already read into memory).

    Same rules and return values as :func:`parse_csv_log`; use this for CSV
    received over the network so the data can never be treated as a path.
    *label* names the source in error messages.
    """
    zone = parse_timezone(tz)
    if text.startswith("\ufeff"):
        text = text[1:]
    delimiter = _detect_delimiter(text)
    try:
        df = pd.read_csv(io.StringIO(text), sep=delimiter, skipinitialspace=True)
    except (pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        raise ValueError(f"Failed to parse CSV file {label}: {exc}") from exc

    # Normalise column names
    col_map: Dict[Any, str] = {}
    # The documented column name always wins, so another column that merely
    # contains "temp" (e.g. "temp_alarm" or "attempt") listed before it cannot
    # be analysed in its place.
    for col in df.columns:
        if str(col).strip().lower().replace(" ", "_").replace("-", "_") == "temperature_celsius":
            col_map[col] = "temperature_celsius"
            break

    fahrenheit_names = (
        "temp_f",
        "temperature_f",
        "temp_fahrenheit",
        "temperature_fahrenheit",
    )
    fahrenheit = False
    for col in df.columns:
        if col in col_map:
            continue
        low = str(col).strip().lower().replace(" ", "_").replace("-", "_")
        if low in ("timestamp", "ts", "time", "datetime"):
            if "timestamp" not in col_map.values():
                col_map[col] = "timestamp"
        elif "temp" in low or low in ("t_c", "tc") or "°f" in low:
            if "temperature_celsius" not in col_map.values():
                col_map[col] = "temperature_celsius"
                fahrenheit = (
                    low in fahrenheit_names
                    or "°f" in low
                    or low.endswith(("(f)", "degf"))
                )
    # Keep only the first match for each role so duplicate columns cannot
    # turn df["timestamp"] into a DataFrame.
    mapped = set(col_map)
    duplicates = [
        c for c in df.columns
        if c not in mapped and str(c).strip().lower().replace(" ", "_").replace("-", "_")
        in ("timestamp", "ts", "time", "datetime")
        or (c not in mapped and "temp" in str(c).strip().lower())
    ]
    df = df.drop(columns=duplicates).rename(columns=col_map)

    found = [str(c) for c in df.columns]
    if "timestamp" not in df.columns:
        raise ValueError(
            f"Cannot find timestamp column in {label}. Found columns: {found}"
        )
    if "temperature_celsius" not in df.columns:
        raise ValueError(
            f"Cannot find temperature column in {label}. Found columns: {found}"
        )

    # Convert timestamps
    ts_raw = df["timestamp"]
    if pd.api.types.is_numeric_dtype(ts_raw):
        timestamps = np.asarray(ts_raw, dtype=float)
        # Epoch milliseconds (13 digits) are common in logger exports.
        if np.all(np.abs(timestamps[np.isfinite(timestamps)]) > 1e11):
            timestamps = timestamps / 1000.0
    else:
        parsed: List[float] = []
        for t in ts_raw:
            parsed.append(_parse_csv_timestamp(t, zone, parsed[-1] if parsed else None))
        timestamps = np.array(parsed, dtype=float)

    # Temperatures: numbers as-is; text columns may use a decimal comma ("5,2").
    temp_raw = df["temperature_celsius"]
    if pd.api.types.is_numeric_dtype(temp_raw):
        temperatures_C = np.asarray(temp_raw, dtype=float)
    else:
        cleaned = temp_raw.astype(str).str.strip().str.replace(",", ".", regex=False)
        cleaned = cleaned.where(temp_raw.notna() & (cleaned != ""), other=None)
        numeric = pd.to_numeric(cleaned, errors="coerce")
        bad = np.asarray(numeric.isna() & cleaned.notna(), dtype=bool)
        if bad.any():
            row = int(np.flatnonzero(bad)[0])
            raise ValueError(
                f"Temperature value {temp_raw.iloc[row]!r} in row {row + 1} of {label} "
                "is not a number"
            )
        temperatures_C = np.asarray(numeric, dtype=float)

    if fahrenheit:
        temperatures_C = (temperatures_C - 32.0) * 5.0 / 9.0
        warnings.warn(
            "Converted CSV temperatures from Fahrenheit to Celsius.", stacklevel=2
        )
    return timestamps, temperatures_C


def parse_json_log(
    data_dict: Dict[str, Any], tz: str = "Asia/Kolkata"
) -> Tuple[np.ndarray, np.ndarray]:
    """Parse a temperature log from a dict (e.g. loaded from JSON).

    Expects keys ``timestamps`` (list of ISO-8601 strings or unix ints)
    and ``temperatures_C`` (list of floats).

    Naive ISO-8601 strings (no UTC offset) are interpreted in the IANA
    timezone *tz*, exactly as in :func:`parse_csv_log`, never in the host
    machine's local time.

    Returns
    -------
    timestamps : np.ndarray  (Unix seconds)
    temperatures_C : np.ndarray  (°C)
    """
    raw_ts = data_dict.get("timestamps", data_dict.get("timestamp", []))
    raw_tc = data_dict.get("temperatures_C", data_dict.get("temperature_celsius", []))

    if not raw_ts or not raw_tc:
        raise ValueError("data_dict must have 'timestamps' and 'temperatures_C' keys")

    zone = parse_timezone(tz)
    if isinstance(raw_ts[0], (int, float)):
        timestamps = np.asarray(raw_ts, dtype=float)
    else:
        parsed: List[float] = []
        for t in raw_ts:
            parsed.append(_parse_csv_timestamp(t, zone, parsed[-1] if parsed else None))
        timestamps = np.array(parsed, dtype=float)

    temperatures_C = np.asarray(raw_tc, dtype=float)
    return timestamps, temperatures_C


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def validate_temperature_log(
    timestamps: np.ndarray, temperatures: np.ndarray
) -> List[str]:
    """Return a list of warning strings for potential data quality issues.

    Checks performed:
    - At least 2 data points
    - Timestamps are strictly increasing
    - Temperatures within physically plausible range (−30 to 60 °C)
    - Logging gaps > 4 hours
    """
    warnings: List[str] = []
    ts = np.asarray(timestamps, dtype=float)
    tc = np.asarray(temperatures, dtype=float)

    if len(ts) < 2:
        warnings.append("Temperature log has fewer than 2 data points.")
        return warnings

    if np.any(np.diff(ts) <= 0):
        warnings.append("Timestamps are not strictly increasing.")

    if np.any(tc < -30) or np.any(tc > 60):
        warnings.append(
            f"Temperature readings outside expected range -30 to 60 °C "
            f"(min={tc.min():.1f}, max={tc.max():.1f})."
        )

    gaps = detect_logging_gaps(ts, max_gap_hours=4.0)
    for gap in gaps:
        warnings.append(
            f"Logging gap of {gap['duration_hours']:.1f} h detected between "
            f"readings at index {gap['index_before']} and {gap['index_after']}."
        )

    return warnings


def detect_freeze_events(
    temperatures_C: np.ndarray, threshold: float = FREEZE_THRESHOLD_C
) -> List[Dict[str, Any]]:
    """Identify contiguous segments where temperature falls below *threshold*.

    Parameters
    ----------
    temperatures_C : array-like
    threshold : float
        Temperature (°C) below which a freeze event is declared. Default ``FREEZE_THRESHOLD_C`` (0°C).

    Returns
    -------
    list of dict
        Each dict has keys: start_index, end_index, min_temp_C, duration_readings.
    """
    tc = np.asarray(temperatures_C, dtype=float)
    below = tc < threshold
    events: List[Dict[str, Any]] = []

    i = 0
    while i < len(below):
        if below[i]:
            j = i
            while j < len(below) and below[j]:
                j += 1
            events.append(
                {
                    "start_index": i,
                    "end_index": j - 1,
                    "min_temp_C": float(np.min(tc[i:j])),
                    "duration_readings": j - i,
                }
            )
            i = j
        else:
            i += 1
    return events


def detect_logging_gaps(
    timestamps: np.ndarray, max_gap_hours: float = 4.0
) -> List[Dict[str, Any]]:
    """Identify intervals larger than *max_gap_hours* in the timestamp series.

    Returns
    -------
    list of dict
        Keys: index_before, index_after, duration_hours.
    """
    ts = np.asarray(timestamps, dtype=float)
    gaps: List[Dict[str, Any]] = []
    diffs_h = np.diff(ts) / 3600.0
    for idx, dh in enumerate(diffs_h):
        if dh > max_gap_hours:
            gaps.append(
                {
                    "index_before": idx,
                    "index_after": idx + 1,
                    "duration_hours": float(dh),
                }
            )
    return gaps


# ---------------------------------------------------------------------------
# Full pipeline runner
# ---------------------------------------------------------------------------


def run_analysis(
    vaccine_type: str,
    timestamps: np.ndarray,
    temperatures_C: np.ndarray,
    initial_potency: float = 1.0,
    n_mc_samples: int = 5_000,
    logger_accuracy_C: float = 0.5,
    rng: Optional[np.random.Generator] = None,
    seed: Optional[int] = None,
) -> AnalysisResult:
    """Run the complete ColdGuard analysis pipeline.

    Parameters
    ----------
    vaccine_type : str
        Key into VACCINE_DB, e.g. "DPT".
    timestamps : array-like
        Unix timestamps in seconds.
    temperatures_C : array-like
        Temperature readings in °C.
    initial_potency : float
        Starting potency fraction (default 1.0 = 100%).
    n_mc_samples : int
        Monte-Carlo sample count.
    logger_accuracy_C : float
        Data-logger 1-sigma accuracy in °C.
    rng : np.random.Generator, optional
        Seeded generator for reproducibility.
    seed : int, optional
        Convenience alternative to *rng*; the same seed gives identical output.

    Raises
    ------
    ValueError
        If the vaccine is unknown, fewer than 2 readings are given, lengths
        differ, readings contain NaN/inf, timestamps are not strictly
        increasing, ``n_mc_samples`` is below 2, ``initial_potency`` is
        outside [0, 1], or ``logger_accuracy_C`` is negative or not finite.

    Returns
    -------
    dict with keys:
        vaccine_type, vaccine_name,
        data_quality_warnings,
        freeze_events,
        logging_gaps,
        point_estimate_potency,
        mkt_C,
        mkt_potency_estimate,
        segment_attribution,
        posterior_summary,
        decision_output (DecisionOutput),
        potency_samples (np.ndarray)
    """
    if vaccine_type not in VACCINE_DB:
        raise ValueError(
            f"Unknown vaccine type '{vaccine_type}'. "
            f"Available: {list(VACCINE_DB.keys())}"
        )

    params = VACCINE_DB[vaccine_type]
    ts = np.asarray(timestamps, dtype=float)
    tc = np.asarray(temperatures_C, dtype=float)

    if len(ts) != len(tc):
        raise ValueError("timestamps and temperatures_C must have the same length")
    if len(ts) < 2:
        raise ValueError("At least 2 temperature readings are required")
    for name, values in (("timestamps", ts), ("temperatures_C", tc)):
        non_finite = np.flatnonzero(~np.isfinite(values))
        if non_finite.size:
            raise ValueError(
                f"Temperature log contains non-finite values at index "
                f"{int(non_finite[0])} in {name}"
            )
    if np.any(np.diff(ts) <= 0):
        raise ValueError(
            "Timestamps must be strictly increasing (found out-of-order or duplicate timestamps)"
        )
    try:
        n_mc_samples = operator.index(n_mc_samples)
    except TypeError:
        raise ValueError("n_mc_samples must be an integer") from None
    if n_mc_samples < 2:
        raise ValueError("n_mc_samples must be at least 2")
    initial_potency = float(initial_potency)
    if not (0.0 <= initial_potency <= 1.0):  # also rejects NaN
        raise ValueError("initial_potency must be a fraction between 0 and 1")
    logger_accuracy_C = float(logger_accuracy_C)
    if not (0.0 <= logger_accuracy_C < math.inf):  # also rejects NaN
        raise ValueError("logger_accuracy_C must be a finite, non-negative number")
    if rng is None:
        if seed is None:
            # No seed given: derive one from the inputs so the same log always
            # gives the same decision (reproducible, auditable). Pass an explicit
            # seed or rng to vary it.
            digest = hashlib.sha256()
            digest.update(vaccine_type.encode())
            digest.update(ts.tobytes())
            digest.update(tc.tobytes())
            digest.update(repr((initial_potency, n_mc_samples, logger_accuracy_C)).encode())
            seed = int.from_bytes(digest.digest()[:8], "big") % (2**63)
        rng = np.random.default_rng(seed)
    else:
        seed = None

    # Data quality
    warnings = validate_temperature_log(ts, tc)
    freeze_events = detect_freeze_events(tc)
    logging_gaps = detect_logging_gaps(ts)

    # Point estimates
    thermal_potency = compute_potency(ts, tc, params.Ea_mean, params.A, initial_potency)
    freeze_retention = compute_freeze_damage_fraction(ts, tc, params)
    point_potency = thermal_potency * freeze_retention
    mkt_C = compute_mkt(tc, Ea=params.Ea_mean, timestamps=ts)
    mkt_pot = mkt_potency_estimate(ts, tc, params)
    segments = compute_segment_attribution(ts, tc, params.Ea_mean, params.A)

    # Bayesian inference
    samples = monte_carlo_potency_distribution(
        ts,
        tc,
        params,
        n_samples=n_mc_samples,
        initial_potency=initial_potency,
        logger_accuracy_C=logger_accuracy_C,
        rng=rng,
    )
    posterior = compute_posterior_summary(
        samples, threshold=params.min_potency_threshold
    )

    # Decision
    decision_out = make_decision(
        posterior,
        params,
        segments,
        freeze_events=freeze_events,
        freeze_damage_retention=freeze_retention,
        logging_gaps=logging_gaps,
    )

    return {
        "vaccine_type": vaccine_type,
        "vaccine_name": params.name,
        "data_quality_warnings": warnings,
        "freeze_events": freeze_events,
        "logging_gaps": logging_gaps,
        "point_estimate_potency": point_potency,
        "freeze_damage_retention": freeze_retention,
        "mkt_C": mkt_C,
        "mkt_potency_estimate": mkt_pot,
        "segment_attribution": segments,
        "posterior_summary": posterior,
        "decision_output": decision_out,
        "potency_samples": samples,
        "seed": seed,
    }
