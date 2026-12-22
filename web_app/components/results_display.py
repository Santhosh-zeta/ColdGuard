"""
Step 3 of the ColdGuard web app: the result.

Layout, top to bottom: the decision card (icon + word + plain-language
explanation), the key numbers as tiles, any safety alerts, tabs with the
charts and the segment table, and the downloads.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import numpy as np
import streamlit as st

from core.decision import MAX_UNMONITORED_GAP_HOURS
from core.vaccine_params import VACCINE_DB
from web_app.analysis_view import (
    NEXT_STEPS,
    RunOptions,
    build_report,
    format_hours,
    report_json,
    segments_csv,
    segments_table,
    time_outside_range,
    to_local,
)
from web_app.components.charts import (
    PLOTLY_CONFIG,
    potency_distribution_chart,
    temperature_timeline_chart,
)
from web_app.pdf_report import generate_pdf_report
from web_app.theme import BRAND, COLD, STRETCH, decision_style, esc, icon


def _tile(label: str, value: str, hint: str = "", accent: Optional[str] = None) -> str:
    style = f' style="--cg-accent:{accent}"' if accent else ""
    cls = "cg-tile cg-tile--accent" if accent else "cg-tile"
    hint_html = f'<div class="cg-tile__hint">{esc(hint)}</div>' if hint else ""
    return (
        f'<div class="{cls}"{style}><div class="cg-tile__label">{esc(label)}</div>'
        f'<div class="cg-tile__value">{esc(value)}</div>{hint_html}</div>'
    )


def _series_from_segments(segments: List[Dict[str, Any]]):
    ts = np.array(
        [s["start_ts"] for s in segments] + ([segments[-1]["end_ts"]] if segments else [])
    )
    tc = np.array(
        [s["start_temp_C"] for s in segments] + ([segments[-1]["end_temp_C"]] if segments else [])
    )
    return ts.astype(float), tc.astype(float)


def render_decision_card(result: Dict[str, Any]) -> None:
    dec = result["decision_output"]
    style = decision_style(dec.decision.value)
    st.markdown(
        f"""
        <section class="cg-decision" role="status" aria-live="polite"
                 style="background:{style.tint};border-color:{style.solid};color:{style.ink}">
          <div class="cg-decision__icon" style="background:{style.solid}">{icon(style.icon, 30)}</div>
          <div>
            <div class="cg-decision__eyebrow">Recommendation for {esc(result["vaccine_name"])}</div>
            <div class="cg-decision__label">{esc(style.label)}</div>
            <div class="cg-decision__headline">{esc(style.headline)}</div>
            <div class="cg-decision__text">{esc(dec.natural_language_explanation)}</div>
          </div>
        </section>
        """,
        unsafe_allow_html=True,
    )


def render_metric_tiles(
    result: Dict[str, Any], exposure: Dict[str, float], threshold: float
) -> None:
    dec = result["decision_output"]
    style = decision_style(dec.decision.value)
    lo, hi = dec.ci_90
    p_ok = result["posterior_summary"].get("prob_above_threshold", dec.confidence)
    mkt = result.get("mkt_C")
    tiles = [
        _tile(
            "Estimated potency",
            f"{dec.estimated_potency_pct:.1f}%",
            "Posterior mean, % of initial potency",
            accent=style.solid,
        ),
        _tile(
            "90% credible interval",
            f"{lo:.1f}–{hi:.1f}%",
            "True potency is in this range with 90% probability",
            accent=BRAND,
        ),
        _tile(
            f"Chance potency ≥ {threshold * 100:.0f}%",
            f"{p_ok * 100:.1f}%",
            "Above 90% gives USE, below 70% gives DISCARD",
            accent=style.solid,
        ),
        _tile(
            "Mean kinetic temperature",
            f"{mkt:.1f} °C" if mkt is not None else "–",
            "Single temperature with the same heat damage",
            accent=BRAND,
        ),
        _tile(
            "Time above 8 °C",
            format_hours(exposure["above_high_h"]),
            "Total time warmer than the safe range",
            accent=decision_style("INVESTIGATE").solid if exposure["above_high_h"] > 0 else None,
        ),
        _tile(
            "Time below 2 °C",
            format_hours(exposure["below_low_h"]),
            (
                f"Of which {format_hours(exposure['below_freeze_h'])} below 0 °C"
                if exposure["below_freeze_h"] > 0
                else "None of it below 0 °C"
                if exposure["below_low_h"] > 0
                else "Total time colder than the safe range"
            ),
            accent=COLD if exposure["below_low_h"] > 0 else None,
        ),
    ]
    st.markdown(f'<div class="cg-tiles" role="list">{"".join(tiles)}</div>', unsafe_allow_html=True)


def render_alerts(result: Dict[str, Any]) -> None:
    params = VACCINE_DB[result["vaccine_type"]]
    freeze_events = result.get("freeze_events", [])
    if freeze_events:
        coldest = min(e["min_temp_C"] for e in freeze_events)
        msg = f"**{len(freeze_events)} freeze event(s)** in this log (coldest {coldest:.1f} °C)."
        if params.freeze_sensitive:
            msg += (
                f" {params.name} is freeze-sensitive and freezing damage cannot be undone. "
                "Do the shake test and look for clumps or sediment before any use."
            )
        st.error(msg)
    gaps = result.get("logging_gaps", [])
    longest = max((g["duration_hours"] for g in gaps), default=0.0)
    if longest > MAX_UNMONITORED_GAP_HOURS:
        st.warning(
            f"The logger recorded nothing for {format_hours(longest)}. ColdGuard cannot see "
            "what happened in that time, so it never gives an automatic USE for this log."
        )


def _render_downloads(report: Dict[str, Any], segments, tz: str, timeline) -> None:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    base = f"coldguard_{report['vaccine_type']}_{report['decision']}_{stamp}"
    c1, c2, c3 = st.columns(3)
    with c1:
        st.download_button(
            "Download PDF report",
            data=generate_pdf_report(report, timeline=timeline),
            file_name=f"{base}.pdf",
            mime="application/pdf",
            type="primary",
            key="dl_pdf",
            help="A one-page summary to attach to an excursion report.",
            **STRETCH,
        )
    with c2:
        st.download_button(
            "Download JSON",
            data=report_json(report),
            file_name=f"{base}.json",
            mime="application/json",
            key="dl_json",
            help="Every number in this result, the options and the audit hash.",
            **STRETCH,
        )
    with c3:
        st.download_button(
            "Download segments CSV",
            data=segments_csv(segments, tz),
            file_name=f"{base}_segments.csv",
            mime="text/csv",
            key="dl_csv",
            help="How much each interval between readings contributed to the potency loss.",
            disabled=not segments,
            **STRETCH,
        )


def render_results(
    analysis_result: Dict[str, Any],
    *,
    timestamps: Optional[np.ndarray] = None,
    temperatures: Optional[np.ndarray] = None,
    options: Optional[RunOptions] = None,
) -> None:
    """Render the full results panel.

    Parameters
    ----------
    analysis_result : dict
        Output of ``core.utils.run_analysis``.
    timestamps, temperatures : np.ndarray, optional
        The analysed log. Rebuilt from the segment attribution when omitted.
    options : RunOptions, optional
        The options used for the run (time zone, samples, ...), for the report.
    """
    params = VACCINE_DB[analysis_result["vaccine_type"]]
    threshold = params.min_potency_threshold
    segments = analysis_result["segment_attribution"]
    if timestamps is None or temperatures is None:
        timestamps, temperatures = _series_from_segments(segments)
    if options is None:
        options = RunOptions(vaccine_type=analysis_result["vaccine_type"], timezone="UTC")
    tz = options.timezone
    exposure = time_outside_range(timestamps, temperatures)
    report = build_report(analysis_result, options, timestamps, temperatures, threshold)

    render_decision_card(analysis_result)
    render_metric_tiles(analysis_result, exposure, threshold)
    render_alerts(analysis_result)

    warnings = analysis_result.get("data_quality_warnings", [])
    quality_label = f"Data quality ({len(warnings)})" if warnings else "Data quality"
    t_temp, t_pot, t_seg, t_quality, t_next = st.tabs(
        [
            "Temperature timeline",
            "Potency distribution",
            "What caused the loss",
            quality_label,
            "What to do next",
        ]
    )

    with t_temp:
        if len(timestamps) > 1:
            st.plotly_chart(
                temperature_timeline_chart(timestamps, temperatures, segments, tz=tz),
                config=PLOTLY_CONFIG,
                key="timeline_chart",
                **STRETCH,
            )
            st.caption(
                "Green band: the 2–8 °C safe range. Orange shading and ▲ markers: readings "
                "above 8 °C. Blue shading and ▼ markers: readings below 2 °C (freezing below 0 °C)."
            )

    with t_pot:
        samples = analysis_result.get("potency_samples")
        if samples is not None and len(samples):
            st.plotly_chart(
                potency_distribution_chart(
                    samples, analysis_result["posterior_summary"], threshold
                ),
                config=PLOTLY_CONFIG,
                key="potency_chart",
                **STRETCH,
            )
            st.caption(
                f"Each bar shows the share of {len(samples):,} simulated outcomes. They differ "
                "because the vaccine's heat sensitivity and the logger's accuracy are not known "
                "exactly. Red bars fall below the vaccine's minimum potency."
            )

    with t_seg:
        if segments:
            table = segments_table(segments, tz)
            show_all = (
                st.checkbox(f"Show all {len(table):,} intervals", value=False, key="seg_show_all")
                if len(table) > 10
                else True
            )
            view = table if show_all else table.head(10)
            st.dataframe(
                view,
                hide_index=True,
                column_config={
                    "Start": st.column_config.DatetimeColumn("Start", format="DD MMM YYYY, HH:mm"),
                    "End": st.column_config.DatetimeColumn("End", format="DD MMM YYYY, HH:mm"),
                    "Duration (h)": st.column_config.NumberColumn(format="%.2f"),
                    "Mean temp (°C)": st.column_config.NumberColumn(format="%.1f"),
                    "Share of loss (%)": st.column_config.ProgressColumn(
                        "Share of loss",
                        help="Share of the total potency loss caused by this interval",
                        format="%.1f%%",
                        min_value=0.0,
                        max_value=max(100.0, float(table["Share of loss (%)"].max() or 0)),
                    ),
                },
                **STRETCH,
            )
            st.caption(
                "Intervals between consecutive readings, largest share of the potency loss "
                "first. Warm intervals cost far more potency per hour than cold ones."
            )
        else:
            st.info("No intervals to show.")

    with t_quality:
        if warnings:
            for w in warnings:
                st.warning(w)
        else:
            st.success("No data-quality problems found in this log.")
        n = report["log"]["readings"]
        st.markdown(
            f"- **Source:** {esc(report['log']['source'] or 'not recorded')}\n"
            f"- **Readings:** {n:,} from {esc(to_local(timestamps[0], tz).strftime('%d %b %Y %H:%M'))} "
            f"to {esc(to_local(timestamps[-1], tz).strftime('%d %b %Y %H:%M'))} ({esc(tz)})\n"
            f"- **Freeze events:** {report['freeze_events_count']} · **Gaps over 4 h:** "
            f"{report['logging_gaps_count']}"
        )

    with t_next:
        style = decision_style(report["decision"])
        st.markdown(f"**{style.label}: typical next steps**")
        st.markdown("\n".join(f"{i}. {s}" for i, s in enumerate(NEXT_STEPS[style.label], 1)))
        st.caption(
            "ColdGuard is a research prototype and not a medical device. Your national "
            "cold-chain SOP and your cold-chain officer have the final say."
        )

    # Extension point: the what-if simulator (#95) and the district dashboard (#75)
    # can reuse `report` (build_report) and the cached runner in app.py.

    st.markdown("##### Download")
    _render_downloads(
        report,
        segments,
        tz,
        timeline={"timestamps": timestamps, "temperatures": temperatures, "timezone": tz},
    )
    seed = analysis_result.get("seed")
    st.caption(
        f"Audit hash `{report['audit_hash'][:16]}…` · {options.n_mc_samples:,} Monte-Carlo "
        f"samples · seed {seed if seed is not None else 'not recorded'}. Keep the PDF or JSON "
        "with your excursion record."
    )
