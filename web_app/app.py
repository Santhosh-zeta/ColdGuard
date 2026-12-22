"""
ColdGuard Streamlit web application.

Run from the repository root (so the theme in ``.streamlit/config.toml`` is
picked up)::

    streamlit run web_app/app.py

The page is one guided flow:

1. **Temperature log**: upload a logger CSV, pick a bundled sample, or type readings.
2. **Vaccine and options**: the vaccine, plus advanced model options.
3. **Result**: USE / INVESTIGATE / DISCARD with potency, credible interval,
   charts, the segment table, and PDF / JSON / CSV downloads.

All science lives in ``core/``; this app only calls its public functions.
"""

from __future__ import annotations

import _repo_path  # noqa: F401  (side effect: puts the repo root on sys.path)

import streamlit as st

from core.utils import run_analysis
from web_app.components.input_form import render_log_step, render_options_step
from web_app.components.layout import (
    render_empty_state,
    render_footer,
    render_hero,
    render_step,
)
from web_app.components.results_display import render_results
from web_app.theme import STRETCH, inject_css

st.set_page_config(
    page_title="ColdGuard · Vaccine potency check",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed",
    menu_items={
        "Get help": "https://github.com/Santhosh-zeta/coldguard/blob/main/docs/USER_GUIDE.md",
        "Report a bug": "https://github.com/Santhosh-zeta/coldguard/issues/new/choose",
        "About": (
            "ColdGuard estimates vaccine potency from cold-chain temperature logs. "
            "Research prototype, not a medical device."
        ),
    },
)


@st.cache_data(show_spinner=False, max_entries=24)
def run_cached(
    vaccine_type: str,
    timestamps,
    temperatures,
    initial_potency: float,
    n_mc_samples: int,
    logger_accuracy_C: float,
):
    """``core.utils.run_analysis`` with caching: the same inputs give the same
    result (the seed is derived from them), so re-running is never needed."""
    return run_analysis(
        vaccine_type=vaccine_type,
        timestamps=timestamps,
        temperatures_C=temperatures,
        initial_potency=initial_potency,
        n_mc_samples=n_mc_samples,
        logger_accuracy_C=logger_accuracy_C,
    )


def _start_over() -> None:
    for key in list(st.session_state.keys()):
        del st.session_state[key]


def main() -> None:
    inject_css()
    render_hero()

    render_step(1, "Temperature log", "Upload a logger file, try a sample, or type readings.")
    log = render_log_step()

    render_step(2, "Vaccine", "Choose the vaccine stored with this logger.")
    options = render_options_step(log)
    run_key = (log.fingerprint, options) if log is not None else None

    analyse = st.button(
        "Analyse vaccine potency",
        type="primary",
        disabled=log is None,
        help=None if log is not None else "Provide a temperature log in step 1 first.",
        **STRETCH,
    )
    if analyse and log is not None:
        with st.spinner("Running the kinetic model and Monte-Carlo simulation…"):
            try:
                result = run_cached(
                    options.vaccine_type,
                    log.timestamps,
                    log.temperatures,
                    options.initial_potency,
                    options.n_mc_samples,
                    options.logger_accuracy_C,
                )
            except ValueError as exc:
                st.session_state.pop("run", None)
                st.error(f"**The analysis could not run on this log.**  \n{exc}")
            except Exception as exc:  # never show a raw traceback to a health worker
                st.session_state.pop("run", None)
                st.error(
                    "**Something went wrong while analysing this log.** Please report it "
                    "with the file (if you can share it) so we can fix it."
                )
                with st.expander("Technical details"):
                    st.code(f"{type(exc).__name__}: {exc}")
            else:
                st.session_state["run"] = {"key": run_key, "result": result, "log": log}

    render_step(3, "Result")
    run = st.session_state.get("run")
    if run is None:
        render_empty_state(
            "Your result will appear here",
            "Add a temperature log and press Analyse. You will get a USE, INVESTIGATE or "
            "DISCARD recommendation, the estimated potency with its uncertainty, charts, "
            "and a PDF report for your records.",
        )
    elif run["key"] != run_key:
        st.info(
            "The log or the options changed since the last analysis. Press "
            "**Analyse vaccine potency** to update the result."
        )
    else:
        render_results(
            run["result"],
            timestamps=run["log"].timestamps,
            temperatures=run["log"].temperatures,
            options=run_key[1],
        )
        st.button("Start over with a new log", on_click=_start_over, **STRETCH)

    render_footer()


main()
