"""
Plotly chart components for the ColdGuard web application.

All charts share one look (``_style``): the ColdGuard palette, readable
fonts, hover templates in plain units, and no chart junk. Out-of-range
readings are marked by shape as well as colour, so the charts still read
for colour-blind users and in greyscale print.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo

import numpy as np
import plotly.graph_objects as go

from web_app.theme import (
    BORDER,
    BRAND,
    COLD,
    DECISION_STYLES,
    INK,
    MUTED,
    SAFE_HIGH_C,
    SAFE_LOW_C,
)

FONT_FAMILY = (
    'Inter, "Segoe UI", system-ui, -apple-system, Roboto, "Noto Sans", '
    '"Helvetica Neue", Arial, sans-serif'
)

WARM = DECISION_STYLES["INVESTIGATE"].solid
OK = DECISION_STYLES["USE"].solid
BAD = DECISION_STYLES["DISCARD"].solid

# Passed to st.plotly_chart(config=...): keep the useful tools, drop the rest.
PLOTLY_CONFIG: Dict[str, Any] = {
    "displaylogo": False,
    "responsive": True,
    "modeBarButtonsToRemove": [
        "select2d",
        "lasso2d",
        "autoScale2d",
        "toggleSpikelines",
        "hoverClosestCartesian",
        "hoverCompareCartesian",
    ],
    "toImageButtonOptions": {"format": "png", "filename": "coldguard_chart", "scale": 2},
}


def _style(fig: go.Figure, height: int, x_title: str, y_title: str) -> go.Figure:
    fig.update_layout(
        height=height,
        template="plotly_white",
        font=dict(family=FONT_FAMILY, size=13, color=INK),
        margin=dict(l=8, r=8, t=36, b=8),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=BORDER, font=dict(color=INK, size=13)),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.0,
            xanchor="left",
            x=0,
            font=dict(size=12, color=MUTED),
            bgcolor="rgba(0,0,0,0)",
        ),
    )
    axis = dict(
        showline=True,
        linecolor=BORDER,
        gridcolor="#EEF2F7",
        zeroline=False,
        ticks="outside",
        tickcolor=BORDER,
        tickfont=dict(color=MUTED, size=12),
        title_font=dict(color=MUTED, size=12),
    )
    fig.update_xaxes(title_text=x_title, **axis)
    fig.update_yaxes(title_text=y_title, **axis)
    return fig


def _local_times(timestamps: Sequence[float], tz: str) -> List[datetime]:
    zone = ZoneInfo(tz)
    return [
        datetime.fromtimestamp(float(t), tz=timezone.utc).astimezone(zone).replace(tzinfo=None)
        for t in timestamps
    ]


def _runs(mask: np.ndarray) -> List[Tuple[int, int]]:
    """``(start, end)`` index pairs of consecutive True values (end inclusive)."""
    runs: List[Tuple[int, int]] = []
    start: Optional[int] = None
    for i, flag in enumerate(mask):
        if flag and start is None:
            start = i
        elif not flag and start is not None:
            runs.append((start, i - 1))
            start = None
    if start is not None:
        runs.append((start, len(mask) - 1))
    return runs


def temperature_timeline_chart(
    timestamps: np.ndarray,
    temperatures: np.ndarray,
    segment_attribution: Optional[List[Dict[str, Any]]] = None,
    *,
    tz: str = "UTC",
    height: int = 380,
    compact: bool = False,
) -> go.Figure:
    """Temperature history with the 2-8 °C safe band and excursions highlighted.

    Parameters
    ----------
    timestamps : np.ndarray
        Unix timestamps (seconds).
    temperatures : np.ndarray
        Temperature readings in °C.
    segment_attribution : list of dict, optional
        Segment breakdown from ``core.arrhenius.compute_segment_attribution``.
        Used to shade warm (> 8 °C) and freezing (< 0 °C) periods; when it is
        omitted the shading is worked out from the readings.
    tz : str
        IANA time zone for the time axis.
    compact : bool
        Small preview version (no labels or legend).
    """
    ts = np.asarray(timestamps, dtype=float)
    temps = np.asarray(temperatures, dtype=float)
    times = _local_times(ts, tz)
    fig = go.Figure()

    # Safe storage band.
    fig.add_hrect(
        y0=SAFE_LOW_C,
        y1=SAFE_HIGH_C,
        fillcolor="rgba(21,128,61,0.09)",
        line_width=0,
        layer="below",
    )
    for y in (SAFE_LOW_C, SAFE_HIGH_C):
        fig.add_hline(y=y, line=dict(color="rgba(21,128,61,0.55)", width=1, dash="dot"))
    if not compact:
        fig.add_annotation(
            xref="paper",
            x=0.005,
            y=SAFE_HIGH_C,
            yanchor="top",
            xanchor="left",
            text="Safe range 2–8 °C",
            showarrow=False,
            font=dict(size=11, color=DECISION_STYLES["USE"].ink),
        )

    # Shade warm and freezing periods, merged into runs to keep the chart light.
    if segment_attribution:
        seg_mean = np.array([s["mean_temp_C"] for s in segment_attribution], dtype=float)
        seg_start = [float(s["start_ts"]) for s in segment_attribution]
        seg_end = [float(s["end_ts"]) for s in segment_attribution]
    else:
        seg_mean = 0.5 * (temps[:-1] + temps[1:]) if temps.size > 1 else np.array([])
        seg_start = list(ts[:-1])
        seg_end = list(ts[1:])
    shading = (
        (seg_mean > SAFE_HIGH_C, "rgba(180,83,9,0.13)"),
        (seg_mean < 0.0, "rgba(29,78,216,0.13)"),
    )
    for mask, colour in shading:
        for a, b in _runs(mask):
            x0, x1 = _local_times([seg_start[a], seg_end[b]], tz)
            fig.add_vrect(x0=x0, x1=x1, fillcolor=colour, line_width=0, layer="below")

    if temps.size and float(temps.min()) < 0.5:
        fig.add_hline(y=0.0, line=dict(color=COLD, width=1, dash="dash"))
        if not compact:
            fig.add_annotation(
                xref="paper",
                x=0.995,
                y=0.0,
                yanchor="bottom",
                xanchor="right",
                text="0 °C freezing",
                showarrow=False,
                font=dict(size=11, color=COLD),
            )

    hover = "<b>%{y:.1f} °C</b><br>%{x|%d %b %Y, %H:%M}<extra>%{customdata}</extra>"
    status = np.where(
        temps > SAFE_HIGH_C,
        "Above 8 °C",
        np.where(temps < 0.0, "Freezing", np.where(temps < SAFE_LOW_C, "Below 2 °C", "In range")),
    )
    fig.add_trace(
        go.Scatter(
            x=times,
            y=temps,
            mode="lines+markers" if (temps.size <= 200 and not compact) else "lines",
            line=dict(color=BRAND, width=2.2),
            marker=dict(size=5, color=BRAND),
            name="Logger reading",
            customdata=status,
            hovertemplate=hover,
        )
    )
    # Out-of-range readings: distinct colour *and* marker shape.
    markers = (
        (temps > SAFE_HIGH_C, "triangle-up", WARM, "Above 8 °C"),
        (temps < SAFE_LOW_C, "triangle-down", COLD, "Below 2 °C"),
    )
    for mask, symbol, colour, name in markers:
        if mask.any():
            fig.add_trace(
                go.Scatter(
                    x=[t for t, m in zip(times, mask) if m],
                    y=temps[mask],
                    mode="markers",
                    marker=dict(
                        symbol=symbol,
                        size=9 if not compact else 6,
                        color=colour,
                        line=dict(color="#FFFFFF", width=1),
                    ),
                    name=name,
                    customdata=status[mask],
                    hovertemplate=hover,
                )
            )

    lo = min(float(temps.min()) - 1.0, 0.0) if temps.size else 0.0
    hi = max(float(temps.max()) + 1.5, SAFE_HIGH_C + 2.0) if temps.size else 10.0
    _style(fig, 190 if compact else height, "" if compact else f"Time ({tz})", "°C")
    fig.update_yaxes(range=[lo, hi])
    fig.update_layout(hovermode="closest", showlegend=not compact)
    if compact:
        fig.update_layout(margin=dict(l=8, r=8, t=8, b=8))
    return fig


def potency_distribution_chart(
    potency_samples: np.ndarray,
    posterior_summary: Dict[str, float],
    threshold: float,
) -> go.Figure:
    """Monte-Carlo potency posterior with the 90 % interval and the minimum.

    Bars below the vaccine's minimum potency are drawn in the DISCARD colour
    and named as such in the legend; bars at or above it in the USE colour.
    """
    pct = np.asarray(potency_samples, dtype=float) * 100.0
    mean_pct = posterior_summary["mean"] * 100.0
    ci_lo = posterior_summary["ci_90_lower"] * 100.0
    ci_hi = posterior_summary["ci_90_upper"] * 100.0
    thresh_pct = threshold * 100.0

    lo, hi = float(np.min(pct)), float(np.max(pct))
    if hi - lo < 1e-6:
        lo, hi = lo - 0.5, hi + 0.5
    counts, edges = np.histogram(pct, bins=np.linspace(lo, hi, 51))
    share = counts / max(pct.size, 1)
    centres = 0.5 * (edges[:-1] + edges[1:])
    width = float(edges[1] - edges[0])
    below = centres < thresh_pct

    fig = go.Figure()
    fig.add_vrect(x0=ci_lo, x1=ci_hi, fillcolor="rgba(11,95,165,0.08)", line_width=0, layer="below")
    hover = "Potency %{x:.1f}%<br>%{y:.1%} of simulations<extra></extra>"
    groups = (
        (~below, OK, f"At or above {thresh_pct:.0f}%"),
        (below, BAD, f"Below the {thresh_pct:.0f}% minimum"),
    )
    for mask, colour, name in groups:
        if mask.any():
            fig.add_trace(
                go.Bar(
                    x=centres[mask],
                    y=share[mask],
                    width=width * 0.92,
                    marker=dict(color=colour, opacity=0.85, line_width=0),
                    name=name,
                    hovertemplate=hover,
                )
            )

    fig.add_vline(x=thresh_pct, line=dict(color=BAD, width=2, dash="dash"))
    fig.add_vline(x=mean_pct, line=dict(color=INK, width=2))
    ymax = float(share.max()) if share.size else 1.0
    fig.add_annotation(
        x=thresh_pct,
        y=ymax * 1.08,
        text=f"Minimum {thresh_pct:.0f}%  ",
        showarrow=False,
        xanchor="right",
        font=dict(size=11, color=BAD),
    )
    fig.add_annotation(
        x=mean_pct,
        y=ymax * 1.08,
        text=f"  Mean {mean_pct:.1f}%",
        showarrow=False,
        xanchor="left" if mean_pct < 97 else "right",
        font=dict(size=11, color=INK),
    )
    fig.add_annotation(
        x=(ci_lo + ci_hi) / 2,
        y=0,
        yref="paper",
        yshift=-38,
        yanchor="top",
        text=f"90% credible interval {ci_lo:.1f}–{ci_hi:.1f}%",
        showarrow=False,
        font=dict(size=11, color=BRAND),
    )

    span_lo = min(lo, thresh_pct)
    x0 = span_lo - max(1.0, 0.04 * (hi - span_lo))
    x1 = min(100.5, max(hi, mean_pct) + 1.0)
    _style(fig, 360, "Estimated potency (% of initial)", "Share of simulations")
    fig.update_layout(bargap=0, hovermode="closest", margin=dict(l=8, r=8, t=36, b=56))
    fig.update_xaxes(range=[x0, x1], ticksuffix="%")
    fig.update_yaxes(tickformat=".0%", range=[0, ymax * 1.2])
    return fig
