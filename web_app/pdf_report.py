"""
One-page (usually) PDF report of a ColdGuard analysis.

``generate_pdf_report(report)`` takes the JSON report the web app builds
(see ``web_app.analysis_view.build_report``) and returns PDF bytes. Every
field is optional, so an older or partial report still renders. Pass
``timeline`` to include a temperature chart drawn with ReportLab's own
graphics (no browser or image libraries needed).
"""

from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
from typing import Any, Dict, List, Optional, Sequence
from xml.sax.saxutils import escape as _xml_escape
from zoneinfo import ZoneInfo

import numpy as np
from reportlab.graphics.shapes import Drawing, Line, PolyLine, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from web_app.analysis_view import NEXT_STEPS
from web_app.theme import BORDER, BRAND, BRAND_DARK, COLD, INK, MUTED, SURFACE_ALT, decision_style

PAGE_W, PAGE_H = A4
MARGIN = 16 * mm
CONTENT_W = PAGE_W - 2 * MARGIN

# The standard PDF fonts only cover Windows-1252; map the few characters our
# text uses outside it, then drop anything else rather than print a box.
_REPLACEMENTS = {"\u2212": "-", "\u2265": ">=", "\u2264": "<=", "\u00a0": " ", "\u2192": "->"}


def _clean(value: Any) -> str:
    text = "" if value is None else str(value)
    for bad, good in _REPLACEMENTS.items():
        text = text.replace(bad, good)
    return text.encode("cp1252", errors="replace").decode("cp1252").replace("\ufffd", "?")


def _p(value: Any) -> str:
    """Clean and escape text for a Paragraph."""
    return _xml_escape(_clean(value))


def _num(value: Any, fmt: str, suffix: str = "", default: str = "N/A") -> str:
    try:
        return f"{float(value):{fmt}}{suffix}"
    except (TypeError, ValueError):
        return default


def _hours(value: Any) -> str:
    try:
        h = float(value)
    except (TypeError, ValueError):
        return "N/A"
    if h <= 0:
        return "0 h"
    if h < 1:
        return f"{max(int(round(h * 60)), 1)} min"
    if h < 48:
        return f"{h:.1f} h"
    return f"{h / 24:.1f} days"


def _styles() -> Dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    ink = colors.HexColor(INK)
    muted = colors.HexColor(MUTED)
    return {
        "brand": ParagraphStyle(
            "brand",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=20,
            leading=24,
            textColor=colors.white,
            alignment=TA_LEFT,
            spaceAfter=0,
        ),
        "brand_sub": ParagraphStyle(
            "brand_sub", parent=base["Normal"], fontSize=10, leading=13, textColor=colors.white
        ),
        "h2": ParagraphStyle(
            "h2",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11.5,
            leading=14,
            textColor=ink,
            spaceBefore=8,
            spaceAfter=4,
            keepWithNext=1,
        ),
        "body": ParagraphStyle(
            "body", parent=base["BodyText"], fontSize=9.2, leading=13, textColor=ink
        ),
        "small": ParagraphStyle(
            "small", parent=base["BodyText"], fontSize=7.8, leading=10.5, textColor=muted
        ),
        "small_ink": ParagraphStyle(
            "small_ink", parent=base["BodyText"], fontSize=8, leading=10.5, textColor=ink
        ),
        "label": ParagraphStyle(
            "label", parent=base["BodyText"], fontSize=7.8, leading=10, textColor=muted
        ),
        "value": ParagraphStyle(
            "value",
            parent=base["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=16,
            textColor=ink,
        ),
        "decision": ParagraphStyle(
            "decision",
            parent=base["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=22,
            leading=26,
            textColor=colors.white,
            alignment=1,
        ),
    }


def _header(report: Dict[str, Any], s: Dict[str, ParagraphStyle]) -> Table:
    generated = _clean(report.get("generated_at", "")) or datetime.now(timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    t = Table(
        [
            [
                Paragraph("ColdGuard", s["brand"]),
                Paragraph(f"Vaccine potency report<br/>Generated {_p(generated)}", s["brand_sub"]),
            ]
        ],
        colWidths=[CONTENT_W * 0.45, CONTENT_W * 0.55],
    )
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(BRAND_DARK)),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
            ]
        )
    )
    return t


def _decision_banner(report: Dict[str, Any], s: Dict[str, ParagraphStyle]) -> Table:
    decision = _clean(report.get("decision", "")).upper() or "N/A"
    style = decision_style(decision)
    known = decision in ("USE", "INVESTIGATE", "DISCARD")
    solid = colors.HexColor(style.solid if known else MUTED)
    tint = colors.HexColor(style.tint if known else SURFACE_ALT)
    ink = colors.HexColor(style.ink if known else INK)
    body = ParagraphStyle("banner_body", parent=s["body"], textColor=ink)
    head = ParagraphStyle(
        "banner_head", parent=body, fontName="Helvetica-Bold", fontSize=10.5, leading=14
    )
    vaccine = report.get("vaccine_name") or report.get("vaccine_type") or "Unknown vaccine"
    explanation = report.get("natural_language_explanation") or "No explanation available."
    right = [
        Paragraph(
            f"{_p(vaccine)}: {_p(style.headline if known else 'No decision recorded.')}", head
        ),
        Spacer(1, 3),
        Paragraph(_p(explanation), body),
    ]
    t = Table(
        [[Paragraph(_p(decision), s["decision"]), right]],
        colWidths=[CONTENT_W * 0.27, CONTENT_W * 0.73],
    )
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), solid),
                ("BACKGROUND", (1, 0), (1, 0), tint),
                ("BOX", (0, 0), (-1, -1), 1.2, solid),
                ("VALIGN", (0, 0), (0, 0), "MIDDLE"),
                ("VALIGN", (1, 0), (1, 0), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    return t


def _figures(report: Dict[str, Any], s: Dict[str, ParagraphStyle]) -> Table:
    ci = report.get("ci_90") or [None, None]
    ci_text = (
        f"{_num(ci[0], '.1f')} - {_num(ci[1], '.1f')}%"
        if isinstance(ci, (list, tuple)) and len(ci) == 2 and None not in ci
        else "N/A"
    )
    threshold = report.get("min_potency_threshold_pct")
    p_label = (
        f"Chance potency >= {float(threshold):.0f}%"
        if threshold is not None
        else "Confidence (P >= threshold)"
    )
    exposure = report.get("exposure_hours") or {}
    cells = [
        ("Estimated potency", _num(report.get("estimated_potency_pct"), ".1f", "%")),
        ("90% credible interval", ci_text),
        (
            p_label,
            _num(
                (report.get("confidence") or 0) * 100
                if report.get("confidence") is not None
                else None,
                ".1f",
                "%",
            ),
        ),
        ("Mean kinetic temperature", _num(report.get("mkt_C"), ".2f", " \u00b0C")),
        ("Time above 8 \u00b0C", _hours(exposure.get("above_8C")) if exposure else "N/A"),
        ("Time below 2 \u00b0C", _hours(exposure.get("below_2C")) if exposure else "N/A"),
    ]
    rows = []
    for i in range(0, len(cells), 3):
        rows.append(
            [
                [Paragraph(_p(label), s["label"]), Paragraph(_p(value), s["value"])]
                for label, value in cells[i : i + 3]
            ]
        )
    t = Table(rows, colWidths=[CONTENT_W / 3] * 3)
    t.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor(BORDER)),
                ("INNERGRID", (0, 0), (-1, -1), 0.6, colors.HexColor(BORDER)),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return t


def _timeline_drawing(timeline: Dict[str, Any]) -> Optional[Drawing]:
    """Temperature line chart with the 2-8 °C band, as ReportLab vector graphics."""
    try:
        ts = np.asarray(timeline["timestamps"], dtype=float)
        tc = np.asarray(timeline["temperatures"], dtype=float)
    except (KeyError, TypeError, ValueError):
        return None
    if ts.size < 2 or ts.size != tc.size or not np.all(np.isfinite(ts)) or ts[-1] <= ts[0]:
        return None
    if ts.size > 800:  # keep the PDF small; the shape survives
        idx = np.unique(np.linspace(0, ts.size - 1, 800).astype(int))
        ts, tc = ts[idx], tc[idx]

    w, h = CONTENT_W, 40 * mm
    left, right, top, bottom = 30, 8, 8, 22
    pw, ph = w - left - right, h - top - bottom
    y_lo = min(float(tc.min()) - 1.0, 0.0)
    y_hi = max(float(tc.max()) + 1.5, 10.0)

    def X(t: float) -> float:
        return left + (t - ts[0]) / (ts[-1] - ts[0]) * pw

    def Y(c: float) -> float:
        return bottom + (c - y_lo) / (y_hi - y_lo) * ph

    d = Drawing(w, h)
    d.add(
        Rect(
            left,
            bottom,
            pw,
            ph,
            fillColor=colors.white,
            strokeColor=colors.HexColor(BORDER),
            strokeWidth=0.6,
        )
    )
    band_lo, band_hi = max(2.0, y_lo), min(8.0, y_hi)
    d.add(
        Rect(
            left,
            Y(band_lo),
            pw,
            Y(band_hi) - Y(band_lo),
            fillColor=colors.HexColor("#E3F4EA"),
            strokeColor=None,
        )
    )
    # y ticks
    step = 5 if (y_hi - y_lo) <= 40 else 10
    tick = np.ceil(y_lo / step) * step
    while tick <= y_hi:
        y = Y(tick)
        d.add(Line(left, y, left + pw, y, strokeColor=colors.HexColor("#EEF2F7"), strokeWidth=0.4))
        d.add(
            String(
                left - 4,
                y - 2.5,
                f"{tick:.0f}",
                fontName="Helvetica",
                fontSize=6.5,
                fillColor=colors.HexColor(MUTED),
                textAnchor="end",
            )
        )
        tick += step
    if y_lo < 0:
        d.add(
            Line(
                left,
                Y(0),
                left + pw,
                Y(0),
                strokeColor=colors.HexColor(COLD),
                strokeWidth=0.6,
                strokeDashArray=[2, 2],
            )
        )
    d.add(
        String(
            left + 4,
            Y(band_hi) - 8,
            "Safe range 2-8 \u00b0C",
            fontName="Helvetica",
            fontSize=6.5,
            fillColor=colors.HexColor("#14532D"),
        )
    )
    d.add(
        String(
            6,
            bottom + ph / 2,
            "\u00b0C",
            fontName="Helvetica",
            fontSize=7,
            fillColor=colors.HexColor(MUTED),
        )
    )
    points: List[float] = []
    for t, c in zip(ts, tc):
        points.extend([X(t), Y(c)])
    d.add(PolyLine(points, strokeColor=colors.HexColor(BRAND), strokeWidth=1.1))
    # Out-of-range readings as small squares, so the PDF reads in greyscale too.
    warm = colors.HexColor(decision_style("INVESTIGATE").solid)
    for t, c in zip(ts, tc):
        if c > 8.0 or c < 2.0:
            d.add(
                Rect(
                    X(t) - 1.8,
                    Y(c) - 1.8,
                    3.6,
                    3.6,
                    strokeColor=None,
                    fillColor=warm if c > 8.0 else colors.HexColor(COLD),
                )
            )
    # x labels: start, middle, end in the log's time zone
    tz = timeline.get("timezone") or "UTC"
    try:
        zone = ZoneInfo(str(tz))
    except Exception:
        zone, tz = ZoneInfo("UTC"), "UTC"
    for frac, anchor in ((0.0, "start"), (0.5, "middle"), (1.0, "end")):
        t = ts[0] + frac * (ts[-1] - ts[0])
        label = (
            datetime.fromtimestamp(t, tz=timezone.utc).astimezone(zone).strftime("%d %b %Y %H:%M")
        )
        d.add(
            String(
                X(t),
                bottom - 9,
                label,
                fontName="Helvetica",
                fontSize=6.5,
                fillColor=colors.HexColor(MUTED),
                textAnchor=anchor,
            )
        )
    d.add(
        String(
            left + pw / 2,
            2,
            f"Time ({_clean(tz)})",
            fontName="Helvetica",
            fontSize=6.5,
            fillColor=colors.HexColor(MUTED),
            textAnchor="middle",
        )
    )
    return d


def _kv_table(rows: Sequence[Sequence[str]], s: Dict[str, ParagraphStyle]) -> Table:
    data = [[Paragraph(_p(k), s["label"]), Paragraph(_p(v), s["small_ink"])] for k, v in rows]
    t = Table(data, colWidths=[CONTENT_W * 0.3, CONTENT_W * 0.7])
    t.setStyle(
        TableStyle(
            [
                ("LINEBELOW", (0, 0), (-1, -2), 0.4, colors.HexColor(BORDER)),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    return t


def _footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.HexColor(MUTED))
    canvas.drawString(
        MARGIN,
        9 * mm,
        "ColdGuard - research prototype, not a medical device. Follow your national "
        "cold-chain SOP; the cold-chain officer has the final say.",
    )
    canvas.drawRightString(PAGE_W - MARGIN, 9 * mm, f"Page {doc.page}")
    canvas.restoreState()


def generate_pdf_report(report: dict, timeline: Optional[Dict[str, Any]] = None) -> bytes:
    """Generate a ColdGuard PDF report from an analysis report dictionary.

    Parameters
    ----------
    report : dict
        The report built by ``web_app.analysis_view.build_report`` (or any
        subset of its keys; missing values print as "N/A").
    timeline : dict, optional
        ``{"timestamps": [...], "temperatures": [...], "timezone": "Asia/Kolkata"}``
        to draw the temperature history.

    Returns
    -------
    bytes
        The PDF document.
    """
    report = report or {}
    s = _styles()
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=16 * mm,
        title="ColdGuard vaccine potency report",
        author="ColdGuard",
        subject=_clean(f"{report.get('vaccine_type', '')} {report.get('decision', '')}").strip(),
    )
    story: List[Any] = [
        _header(report, s),
        Spacer(1, 8),
        _decision_banner(report, s),
        Spacer(1, 8),
        _figures(report, s),
    ]

    if timeline:
        drawing = _timeline_drawing(timeline)
        if drawing is not None:
            story += [Paragraph("Temperature history", s["h2"]), drawing]

    decision = _clean(report.get("decision", "")).upper()
    if decision in NEXT_STEPS:
        steps = "".join(f"{i}. {_p(step)}<br/>" for i, step in enumerate(NEXT_STEPS[decision], 1))
        story += [Paragraph("Typical next steps", s["h2"]), Paragraph(steps, s["body"])]

    story.append(Paragraph("Data quality", s["h2"]))
    warnings = report.get("data_quality_warnings") or []
    if warnings:
        for warning in warnings:
            story.append(Paragraph(f"\u2022 {_p(warning)}", s["body"]))
    else:
        story.append(Paragraph("No data quality warnings were reported.", s["body"]))
    story.append(
        Paragraph(
            f"<b>Freeze events detected:</b> {_p(report.get('freeze_events_count', 0))} &nbsp; "
            f"<b>Logging gaps over 4 h:</b> {_p(report.get('logging_gaps_count', 'N/A'))}",
            s["body"],
        )
    )

    log = report.get("log") or {}
    options = report.get("options") or {}
    details = [
        ("Main driver", report.get("primary_degradation_cause") or "Not specified"),
        ("Vaccine", f"{report.get('vaccine_name', 'N/A')} ({report.get('vaccine_type', 'N/A')})"),
        ("Decision", report.get("decision", "N/A")),
    ]
    if log:
        details += [
            ("Temperature log", log.get("source") or "not recorded"),
            ("Period", f"{log.get('start', 'N/A')} to {log.get('end', 'N/A')}"),
            (
                "Readings",
                f"{log.get('readings', 'N/A')} (min {_num(log.get('min_C'), '.1f')} "
                f"\u00b0C, max {_num(log.get('max_C'), '.1f')} \u00b0C)",
            ),
        ]
    if options:
        details.append(
            (
                "Model options",
                (
                    f"initial potency {_num((options.get('initial_potency') or 0) * 100, '.0f', '%')}, "
                    f"{options.get('n_mc_samples', 'N/A')} Monte-Carlo samples, logger accuracy "
                    f"+/-{_num(options.get('logger_accuracy_C'), '.1f')} \u00b0C, "
                    f"seed {options.get('seed', 'N/A')}"
                ),
            )
        )
    details.append(("Audit hash", report.get("audit_hash", "N/A")))
    story += [Paragraph("Analysis details", s["h2"]), _kv_table(details, s)]
    story += [
        Spacer(1, 6),
        Paragraph(
            "The estimate combines an Arrhenius kinetic model of heat damage with Monte-Carlo "
            "uncertainty in the vaccine's parameters and the logger's accuracy. The audit hash "
            "lets anyone check that this report matches the analysis that produced it.",
            s["small"],
        ),
    ]

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()
