"""
Design system for the ColdGuard web app.

One place for colours, decision styles, icons and the small CSS layer, so the
page, the charts and the PDF report all look like the same product.

This module does not import Streamlit at load time, so the PDF report and
the tests can use the same tokens.

Every text/background pair used for a decision passes WCAG 2.1 AA (4.5:1 for
normal text); ``tests/test_web_ui.py`` checks this. Decisions are never shown
by colour alone: each one has an icon *and* its word (USE / INVESTIGATE /
DISCARD).
"""

from __future__ import annotations

import html
from dataclasses import dataclass
from importlib import metadata
from typing import Dict

# ---------------------------------------------------------------------------
# Colour tokens
# ---------------------------------------------------------------------------

BRAND = "#0B5FA5"  # primary blue (6.6:1 on white)
BRAND_DARK = "#0B3D6E"
INK = "#0F1B2D"  # body text
MUTED = "#475569"  # secondary text (7.6:1 on white)
BORDER = "#D9E2EC"
SURFACE = "#FFFFFF"
SURFACE_ALT = "#F4F7FB"
COLD = "#1D4ED8"  # freezing / below range

# Safe storage band for vaccines in the 2-8 °C cold chain.
SAFE_LOW_C = 2.0
SAFE_HIGH_C = 8.0


@dataclass(frozen=True)
class DecisionStyle:
    """Visual treatment for one decision."""

    label: str
    solid: str  # badge background, white text on it passes AA
    ink: str  # text colour on ``tint``
    tint: str  # card background
    icon: str  # key into ICONS
    headline: str  # one plain-language line for health workers


DECISION_STYLES: Dict[str, DecisionStyle] = {
    "USE": DecisionStyle(
        label="USE",
        solid="#15803D",
        ink="#14532D",
        tint="#ECFDF3",
        icon="check",
        headline="Safe to use. Potency is very likely above the minimum.",
    ),
    "INVESTIGATE": DecisionStyle(
        label="INVESTIGATE",
        solid="#B45309",
        ink="#78350F",
        tint="#FFF7E6",
        icon="alert",
        headline="Hold the vials and check before use. The result is uncertain.",
    ),
    "DISCARD": DecisionStyle(
        label="DISCARD",
        solid="#B91C1C",
        ink="#7F1D1D",
        tint="#FEF2F2",
        icon="stop",
        headline="Do not use. Potency is likely below the minimum.",
    ),
}


def decision_style(decision: str) -> DecisionStyle:
    """Return the style for a decision value (``"USE"`` etc.)."""
    return DECISION_STYLES.get(str(decision).upper(), DECISION_STYLES["INVESTIGATE"])


# ---------------------------------------------------------------------------
# Icons (inline SVG, Lucide-style strokes; decorative, so aria-hidden)
# ---------------------------------------------------------------------------

_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="{size}" '
    'height="{size}" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" '
    'focusable="false">{body}</svg>'
)

ICONS: Dict[str, str] = {
    "check": '<circle cx="12" cy="12" r="10"/><path d="m8 12 3 3 5-6"/>',
    "alert": (
        '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z"/>'
        '<path d="M12 9v4"/><path d="M12 17h.01"/>'
    ),
    "stop": (
        '<polygon points="7.9 2 16.1 2 22 7.9 22 16.1 16.1 22 7.9 22 2 16.1 2 7.9"/>'
        '<path d="m15 9-6 6"/><path d="m9 9 6 6"/>'
    ),
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z"/>',
    "thermo": '<path d="M14 14.8V4a2 2 0 0 0-4 0v10.8a4 4 0 1 0 4 0Z"/>',
    "info": '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
    "chart": '<path d="M3 3v18h18"/><path d="m7 15 4-4 3 3 5-6"/>',
    "snow": (
        '<path d="M12 2v20"/><path d="m4.9 4.9 14.2 14.2"/><path d="M2 12h20"/>'
        '<path d="m19.1 4.9-14.2 14.2"/>'
    ),
}


def icon(name: str, size: int = 20) -> str:
    """Return an inline SVG icon (empty string for an unknown name)."""
    body = ICONS.get(name)
    return _SVG.format(size=size, body=body) if body else ""


def esc(value: object) -> str:
    """HTML-escape any value for use inside our markup."""
    return html.escape(str(value), quote=True)


# ---------------------------------------------------------------------------
# Contrast helpers (used by the tests, handy when adding colours)
# ---------------------------------------------------------------------------


def _relative_luminance(hex_colour: str) -> float:
    h = hex_colour.lstrip("#")
    channels = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast_ratio(fg: str, bg: str) -> float:
    """WCAG 2.1 contrast ratio between two ``#RRGGBB`` colours."""
    a, b = sorted((_relative_luminance(fg), _relative_luminance(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


# ---------------------------------------------------------------------------
# CSS layer
# ---------------------------------------------------------------------------

_CSS = f"""
<style>
:root {{
  --cg-brand: {BRAND};
  --cg-brand-dark: {BRAND_DARK};
  --cg-ink: {INK};
  --cg-muted: {MUTED};
  --cg-border: {BORDER};
  --cg-surface: {SURFACE};
  --cg-surface-alt: {SURFACE_ALT};
  --cg-radius: 14px;
  --cg-shadow: 0 1px 2px rgba(15,27,45,.06), 0 4px 16px rgba(15,27,45,.06);
}}

/* Readable line length on wide screens, comfortable padding on phones. */
.block-container {{ max-width: 1180px; padding-top: 1.5rem; padding-bottom: 4rem; }}
@media (max-width: 640px) {{
  .block-container {{ padding-left: .9rem; padding-right: .9rem; padding-top: .75rem; }}
}}

/* Cards carry their own colours so they stay readable in light and dark themes. */
.cg-card {{
  background: var(--cg-surface); color: var(--cg-ink);
  border: 1px solid var(--cg-border); border-radius: var(--cg-radius);
  box-shadow: var(--cg-shadow); padding: 1.1rem 1.25rem;
}}

/* Hero */
.cg-hero {{
  background: linear-gradient(135deg, var(--cg-brand-dark) 0%, var(--cg-brand) 100%);
  color: #FFFFFF; border-radius: 18px; padding: 1.6rem 1.75rem 1.4rem;
  margin-bottom: 1.25rem; box-shadow: var(--cg-shadow);
}}
.cg-hero__brand {{ display:flex; align-items:center; gap:.6rem; }}
.cg-hero__brand svg {{ flex: none; }}
.cg-hero h1 {{
  color:#FFFFFF; font-size: clamp(1.6rem, 4vw, 2.2rem); font-weight: 750;
  letter-spacing: -.02em; margin: 0; padding: 0; line-height: 1.15;
}}
.cg-hero p {{ color:#FFFFFF; opacity:.92; font-size: 1.05rem; margin: .5rem 0 0; max-width: 46rem; }}
.cg-notice {{
  display:inline-flex; align-items:flex-start; gap:.5rem; margin-top: 1rem;
  background: rgba(255,255,255,.14); border: 1px solid rgba(255,255,255,.35);
  border-radius: 10px; padding: .5rem .75rem; font-size: .9rem; color:#FFFFFF;
}}
.cg-notice svg {{ flex:none; margin-top: 1px; }}

/* Step headers */
.cg-step {{ display:flex; align-items:center; gap:.75rem; margin: 1.6rem 0 .6rem; }}
.cg-step__num {{
  flex:none; width: 2rem; height: 2rem; border-radius: 999px;
  background: var(--cg-brand); color:#FFFFFF; font-weight:700;
  display:flex; align-items:center; justify-content:center; font-size: .95rem;
}}
.cg-step__title {{ font-size: 1.2rem; font-weight: 700; line-height:1.2; }}
.cg-step__sub {{ font-size: .9rem; opacity: .8; }}

/* Decision card */
.cg-decision {{
  border-radius: 18px; padding: 1.4rem 1.5rem; border: 2px solid;
  display:flex; gap: 1.1rem; align-items:flex-start; box-shadow: var(--cg-shadow);
}}
.cg-decision__icon {{
  flex:none; width: 3.5rem; height: 3.5rem; border-radius: 999px;
  display:flex; align-items:center; justify-content:center; color:#FFFFFF;
}}
.cg-decision__eyebrow {{ font-size:.8rem; font-weight:700; letter-spacing:.08em; text-transform:uppercase; }}
.cg-decision__label {{ font-size: clamp(1.8rem, 5vw, 2.4rem); font-weight: 800; letter-spacing: -.01em; line-height:1.1; }}
.cg-decision__headline {{ font-size: 1.05rem; font-weight: 600; margin-top: .25rem; }}
.cg-decision__text {{ font-size: .98rem; margin-top: .6rem; line-height: 1.55; }}
.cg-decision__meta {{ font-size: .85rem; margin-top: .6rem; opacity: .9; }}
@media (max-width: 640px) {{
  .cg-decision {{ flex-direction: column; padding: 1.1rem; }}
}}

/* Metric tiles */
.cg-tiles {{
  display:grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: .75rem; margin: 1rem 0 .5rem;
}}
.cg-tile {{
  background: var(--cg-surface); color: var(--cg-ink);
  border: 1px solid var(--cg-border); border-radius: 12px; padding: .85rem 1rem;
}}
.cg-tile__label {{ font-size: .8rem; color: var(--cg-muted); font-weight: 600; }}
.cg-tile__value {{ font-size: 1.55rem; font-weight: 750; margin-top: .15rem; font-variant-numeric: tabular-nums; }}
.cg-tile__hint {{ font-size: .78rem; color: var(--cg-muted); margin-top: .2rem; line-height:1.35; }}
.cg-tile--accent {{ border-left: 4px solid var(--cg-accent, var(--cg-brand)); }}

/* Small pills / badges */
.cg-pill {{
  display:inline-flex; align-items:center; gap:.35rem; border-radius: 999px;
  padding: .15rem .6rem; font-size: .8rem; font-weight: 600;
  background: var(--cg-surface-alt); color: var(--cg-ink); border: 1px solid var(--cg-border);
}}
.cg-pills {{ display:flex; flex-wrap:wrap; gap:.4rem; margin:.35rem 0 .25rem; }}

/* Empty state */
.cg-empty {{
  text-align:center; padding: 2rem 1.25rem; border: 1.5px dashed var(--cg-border);
  border-radius: var(--cg-radius); background: var(--cg-surface-alt); color: var(--cg-ink);
}}
.cg-empty__icon {{ color: var(--cg-brand); }}
.cg-empty h3 {{ margin: .5rem 0 .25rem; font-size: 1.1rem; color: var(--cg-ink); }}
.cg-empty p {{ margin: 0 auto; max-width: 34rem; color: var(--cg-muted); font-size: .95rem; }}

.sr-only {{
  position:absolute; width:1px; height:1px; padding:0; margin:-1px; overflow:hidden;
  clip:rect(0,0,0,0); white-space:nowrap; border:0;
}}

.cg-footer {{ margin-top: 3rem; font-size: .82rem; opacity:.75; text-align:center; }}

/* Bigger tap targets on touch screens. */
@media (pointer: coarse) {{
  .stButton > button, .stDownloadButton > button {{ min-height: 2.9rem; }}
}}
</style>
"""


def inject_css() -> None:
    """Add the ColdGuard CSS layer to the page (call once per run)."""
    import streamlit as st

    st.markdown(_CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Streamlit version compatibility
# ---------------------------------------------------------------------------


def _streamlit_version() -> tuple:
    try:
        version = metadata.version("streamlit")
    except metadata.PackageNotFoundError:  # pragma: no cover - streamlit not installed
        return (0, 0)
    parts = []
    for piece in version.split(".")[:2]:
        digits = "".join(ch for ch in piece if ch.isdigit())
        parts.append(int(digits or 0))
    return tuple(parts)


# Streamlit 1.50+ prefers ``width="stretch"``; older releases only know
# ``use_container_width``. Spread this into full-width widgets.
STRETCH: Dict[str, object] = (
    {"width": "stretch"} if _streamlit_version() >= (1, 50) else {"use_container_width": True}
)
