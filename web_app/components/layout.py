"""
Page furniture shared by every state of the app: hero, step headers,
empty state and footer.
"""

from __future__ import annotations

import streamlit as st

from web_app.theme import esc, icon


def render_hero() -> None:
    """Brand header with the one-line purpose and the safety notice."""
    st.markdown(
        f"""
        <header class="cg-hero" role="banner">
          <div class="cg-hero__brand">{icon("shield", 30)}<h1>ColdGuard</h1></div>
          <p>Check whether vaccines are still potent after a cold-chain break. Upload a
          temperature log, pick the vaccine, and get a clear <b>USE</b>,
          <b>INVESTIGATE</b> or <b>DISCARD</b> recommendation with its uncertainty.</p>
          <div class="cg-notice" role="note">{icon("info", 18)}<span><b>Research prototype,
          not a medical device.</b> Use it alongside, never instead of, your national
          cold-chain SOP, the vaccine vial monitor (VVM) and the shake test.</span></div>
        </header>
        """,
        unsafe_allow_html=True,
    )


def render_step(number: int, title: str, subtitle: str = "") -> None:
    """Numbered step header (``1 Temperature log``)."""
    sub = f'<div class="cg-step__sub">{esc(subtitle)}</div>' if subtitle else ""
    st.markdown(
        f"""
        <div class="cg-step">
          <div class="cg-step__num" aria-hidden="true">{number}</div>
          <div><div class="cg-step__title"><span class="sr-only">Step {number}: </span>{esc(title)}</div>{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_empty_state(title: str, body: str, icon_name: str = "chart") -> None:
    st.markdown(
        f"""
        <div class="cg-empty">
          <div class="cg-empty__icon">{icon(icon_name, 34)}</div>
          <h3>{esc(title)}</h3>
          <p>{esc(body)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_footer() -> None:
    st.markdown(
        """
        <div class="cg-footer">
          ColdGuard is open-source research software (MIT licence). It estimates potency
          with an Arrhenius kinetic model and Monte-Carlo uncertainty; it does not replace
          laboratory testing or official guidance.
        </div>
        """,
        unsafe_allow_html=True,
    )
