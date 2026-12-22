"""
Steps 1 and 2 of the ColdGuard web app: the temperature log and the vaccine.

Step 1 accepts a logger CSV, one of the bundled sample logs, or readings
typed into a table. CSV files go through ``core.utils.parse_csv_log`` (the
same parser as the CLI and API), so delimiters, decimal commas, byte-order
marks and epoch timestamps all work the same everywhere.
"""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo, available_timezones

import numpy as np
import pandas as pd
import streamlit as st

from core.vaccine_params import VACCINE_DB
from web_app.analysis_view import (
    CSV_TEMPLATE,
    LogInputError,
    RunOptions,
    check_log,
    format_hours,
    parse_uploaded_log,
    summarise_log,
    to_local,
)
from web_app.components.charts import PLOTLY_CONFIG, temperature_timeline_chart
from web_app.samples import available_samples
from web_app.theme import STRETCH, esc, icon

DEFAULT_TZ = "Asia/Kolkata"
_COMMON_TZ = [
    "Asia/Kolkata",
    "UTC",
    "Asia/Dhaka",
    "Asia/Kathmandu",
    "Asia/Karachi",
    "Africa/Nairobi",
    "Africa/Lagos",
    "Europe/London",
    "America/New_York",
]

MODE_UPLOAD = "Upload a CSV"
MODE_SAMPLE = "Try a sample log"
MODE_MANUAL = "Type readings"


@dataclass
class LoadedLog:
    """A temperature log that passed every check and is ready to analyse."""

    timestamps: np.ndarray
    temperatures: np.ndarray
    label: str
    timezone: str
    suggested_vaccine: Optional[str] = None

    @property
    def fingerprint(self) -> str:
        h = hashlib.sha256()
        h.update(np.ascontiguousarray(self.timestamps).tobytes())
        h.update(np.ascontiguousarray(self.temperatures).tobytes())
        return h.hexdigest()[:16]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


@st.cache_data(show_spinner=False, max_entries=16)
def _parse_bytes(data: bytes, tz: str):
    return parse_uploaded_log(io.BytesIO(data), tz)


@st.cache_data(show_spinner=False, max_entries=32)
def _parse_sample(path: str, tz: str):
    return parse_uploaded_log(path, tz)


@st.cache_data(show_spinner=False)
def _timezones() -> List[str]:
    rest = sorted(z for z in available_timezones() if "/" in z and z not in _COMMON_TZ)
    return _COMMON_TZ + rest


def show_input_error(err: LogInputError) -> None:
    """Show a log problem as a friendly message (never a traceback)."""
    parts = [f"**{err.title}**"]
    if err.detail:
        parts.append(err.detail)
    if err.hint:
        parts.append(f"How to fix it: {err.hint}")
    st.error("  \n".join(parts))


def _template_download() -> None:
    st.download_button(
        "Download a CSV template",
        data=CSV_TEMPLATE,
        file_name="coldguard_template.csv",
        mime="text/csv",
        key="template_csv",
    )


def _default_manual_table(tz: str) -> pd.DataFrame:
    start = datetime.now(ZoneInfo(tz)).replace(minute=0, second=0, microsecond=0, tzinfo=None)
    start -= timedelta(hours=11)
    temps = [4.2, 4.0, 4.1, 4.3, 6.5, 9.8, 11.2, 8.4, 5.6, 4.4, 4.1, 4.0]
    return pd.DataFrame(
        {
            "Time": [start + timedelta(hours=i) for i in range(len(temps))],
            "Temperature (°C)": temps,
        }
    )


def _on_sample_change() -> None:
    sample = available_samples().get(st.session_state.get("sample_file", ""))
    if sample and sample.vaccine in VACCINE_DB:
        st.session_state["vaccine"] = sample.vaccine


# ---------------------------------------------------------------------------
# Step 1: temperature log
# ---------------------------------------------------------------------------


def render_log_step() -> Optional[LoadedLog]:
    """Render step 1 and return the loaded log, or None if there is none yet."""
    col_mode, col_tz = st.columns([3, 2])
    with col_mode:
        mode = st.radio(
            "How would you like to provide the log?",
            [MODE_UPLOAD, MODE_SAMPLE, MODE_MANUAL],
            horizontal=True,
            key="source_mode",
        )
    with col_tz:
        tz = st.selectbox(
            "Logger time zone",
            _timezones(),
            index=0,
            key="timezone",
            help="Used for timestamps without a UTC offset, and for the chart's time axis.",
        )

    log: Optional[LoadedLog] = None
    try:
        if mode == MODE_UPLOAD:
            log = _upload_source(tz)
        elif mode == MODE_SAMPLE:
            log = _sample_source(tz)
        else:
            log = _manual_source(tz)
    except LogInputError as err:
        show_input_error(err)
        if mode == MODE_UPLOAD:
            _template_download()
        return None

    if log is not None:
        _render_log_preview(log)
    return log


def _upload_source(tz: str) -> Optional[LoadedLog]:
    uploaded = st.file_uploader(
        "Temperature log (CSV)",
        type=["csv", "txt"],
        key="upload",
        help=(
            "One reading per row: a timestamp column (ISO date-time or Unix seconds) and a "
            "temperature column in °C. Comma, semicolon or tab separated; decimal commas work."
        ),
    )
    if uploaded is None:
        st.caption(
            "No logger file to hand? Choose **Try a sample log** above, or download the "
            "template to see the expected format."
        )
        _template_download()
        return None
    ts, tc = _parse_bytes(uploaded.getvalue(), tz)
    return LoadedLog(ts, tc, label=uploaded.name, timezone=tz)


def _sample_source(tz: str) -> Optional[LoadedLog]:
    samples = available_samples()
    if not samples:
        st.warning("The sample logs in data/raw/ were not found in this installation.")
        return None
    if st.session_state.get("sample_file") not in samples:
        st.session_state["sample_file"] = next(iter(samples))
        _on_sample_change()
    choice = st.selectbox(
        "Sample scenario",
        list(samples),
        format_func=lambda f: samples[f].title,
        key="sample_file",
        on_change=_on_sample_change,
    )
    sample = samples[choice]
    st.caption(f"{sample.description} Suggested vaccine: **{sample.vaccine}**.")
    ts, tc = _parse_sample(sample.path, tz)
    return LoadedLog(
        ts,
        tc,
        label=f"Sample: {sample.filename}",
        timezone=tz,
        suggested_vaccine=sample.vaccine,
    )


def _manual_source(tz: str) -> Optional[LoadedLog]:
    st.caption(
        "Edit the table: one row per reading, times in the logger time zone. Add a row "
        "with the **+** below the table; select rows and press Delete to remove them."
    )
    if "manual_table" not in st.session_state:
        st.session_state["manual_table"] = _default_manual_table(tz)
    edited = st.data_editor(
        st.session_state["manual_table"],
        num_rows="dynamic",
        hide_index=True,
        key="manual_editor",
        column_config={
            "Time": st.column_config.DatetimeColumn("Time", format="YYYY-MM-DD HH:mm"),
            "Temperature (°C)": st.column_config.NumberColumn(
                "Temperature (°C)", min_value=-30.0, max_value=60.0, step=0.1, format="%.1f"
            ),
        },
        **STRETCH,
    )
    rows = edited.dropna(how="all")
    if rows.empty:
        raise LogInputError("The table is empty.", "", "Add at least 2 readings.")
    zone = ZoneInfo(tz)
    times = pd.to_datetime(rows["Time"], errors="coerce")
    ts = np.array(
        [
            t.to_pydatetime().replace(tzinfo=zone).timestamp() if pd.notna(t) else np.nan
            for t in times
        ],
        dtype=float,
    )
    tc = pd.to_numeric(rows["Temperature (°C)"], errors="coerce").to_numpy(dtype=float)
    ts, tc = check_log(ts, tc, first_row=1)
    return LoadedLog(ts, tc, label="Typed readings", timezone=tz)


def _render_log_preview(log: LoadedLog) -> None:
    s = summarise_log(log.timestamps, log.temperatures)
    start = to_local(s["start_ts"], log.timezone).strftime("%d %b %Y, %H:%M")
    pills = [
        (icon("check", 14), f"{s['n']:,} readings"),
        (icon("chart", 14), f"{format_hours(s['span_hours'])} from {start}"),
        (icon("info", 14), f"one every {format_hours(s['median_interval_hours'])}"),
        (icon("thermo", 14), f"{s['min_C']:.1f} to {s['max_C']:.1f} °C"),
    ]
    st.markdown(
        '<div class="cg-pills" aria-label="Log summary">'
        + "".join(f'<span class="cg-pill">{i}{esc(t)}</span>' for i, t in pills)
        + "</div>",
        unsafe_allow_html=True,
    )
    st.plotly_chart(
        temperature_timeline_chart(log.timestamps, log.temperatures, tz=log.timezone, compact=True),
        config={**PLOTLY_CONFIG, "displayModeBar": False},
        key="preview_chart",
        **STRETCH,
    )
    with st.expander("View the readings"):
        local = [to_local(t, log.timezone).replace(tzinfo=None) for t in log.timestamps]
        st.dataframe(
            pd.DataFrame({"Time": local, "Temperature (°C)": log.temperatures}),
            hide_index=True,
            height=260,
            **STRETCH,
        )


# ---------------------------------------------------------------------------
# Step 2: vaccine and options
# ---------------------------------------------------------------------------


def render_options_step(log: Optional[LoadedLog]) -> RunOptions:
    """Render step 2 and return the chosen run options."""
    keys = list(VACCINE_DB)
    if st.session_state.get("vaccine") not in keys:
        st.session_state["vaccine"] = "DPT" if "DPT" in keys else keys[0]
    vaccine = st.selectbox(
        "Vaccine",
        keys,
        format_func=lambda k: f"{k} · {VACCINE_DB[k].name}",
        key="vaccine",
    )
    p = VACCINE_DB[vaccine]
    shelf_months = p.shelf_life_hours / (24 * 30.4375)
    ref_c = p.ref_temp_K - 273.15
    freeze_text = "Freeze-sensitive: never freeze" if p.freeze_sensitive else "Not freeze-sensitive"
    st.markdown(
        '<div class="cg-pills">'
        f'<span class="cg-pill">{icon("shield", 14)}Minimum potency '
        f"{p.min_potency_threshold * 100:.0f}%</span>"
        f'<span class="cg-pill">{icon("thermo", 14)}Shelf life about {shelf_months:.0f} '
        f"months at {ref_c:.0f} °C</span>"
        f'<span class="cg-pill">{icon("snow", 14)}{freeze_text}</span></div>',
        unsafe_allow_html=True,
    )

    with st.expander("Advanced options"):
        c1, c2 = st.columns(2)
        with c1:
            initial = st.slider(
                "Initial potency at manufacture (%)",
                80,
                100,
                100,
                1,
                key="initial_potency",
                help="Use 100% unless the batch certificate states otherwise.",
            )
            accuracy = st.number_input(
                "Logger accuracy (± °C, 1 sigma)",
                0.1,
                3.0,
                0.5,
                0.1,
                key="logger_accuracy",
                help="From the logger's datasheet. A less accurate logger widens the interval.",
            )
        with c2:
            n_mc = st.select_slider(
                "Monte-Carlo samples",
                options=[500, 1000, 2000, 5000, 10000],
                value=2000,
                key="n_mc_samples",
                help="More samples give a smoother, more precise estimate but take longer.",
            )
            st.caption(
                "Results are reproducible: the same log and options always give the same "
                "answer. The random seed is derived from the inputs and saved in the report."
            )

    return RunOptions(
        vaccine_type=vaccine,
        initial_potency=initial / 100.0,
        n_mc_samples=int(n_mc),
        logger_accuracy_C=float(accuracy),
        timezone=log.timezone if log else DEFAULT_TZ,
        source_label=log.label if log else "",
    )


# ---------------------------------------------------------------------------
# Backwards-compatible entry point
# ---------------------------------------------------------------------------


def render_input_form() -> Optional[Dict[str, Any]]:
    """Render steps 1-2 with an Analyse button (the earlier component API).

    Returns the arguments ``core.utils.run_analysis`` needs once the user
    presses Analyse, otherwise None. The app itself uses the step functions.
    """
    log = render_log_step()
    options = render_options_step(log)
    pressed = st.button("Analyse vaccine potency", type="primary", disabled=log is None, **STRETCH)
    if pressed and log is not None:
        return {
            "vaccine_type": options.vaccine_type,
            "timestamps": log.timestamps,
            "temperatures_C": log.temperatures,
            "initial_potency": options.initial_potency,
            "n_mc_samples": options.n_mc_samples,
            "logger_accuracy_C": options.logger_accuracy_C,
        }
    return None
