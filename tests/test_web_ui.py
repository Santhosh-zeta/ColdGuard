"""Tests for the web app's design tokens, helpers, charts and the app itself."""

from __future__ import annotations

import io
from pathlib import Path

import numpy as np
import pytest

from web_app import analysis_view as av
from web_app.theme import DECISION_STYLES, INK, MUTED, SURFACE, SURFACE_ALT, contrast_ratio

HOUR = 3600.0
REPO = Path(__file__).resolve().parents[1]
DEMO = str(REPO / "data" / "raw" / "demo_dpt_power_outage.csv")


# ---------------------------------------------------------------- design system


@pytest.mark.parametrize("name", ["USE", "INVESTIGATE", "DISCARD"])
def test_decision_colours_pass_wcag_aa(name):
    style = DECISION_STYLES[name]
    assert contrast_ratio("#FFFFFF", style.solid) >= 4.5  # badge / icon
    assert contrast_ratio(style.ink, style.tint) >= 4.5  # card text
    assert style.label == name and style.icon  # never colour alone


def test_body_text_colours_pass_wcag_aa():
    for bg in (SURFACE, SURFACE_ALT):
        assert contrast_ratio(INK, bg) >= 7
        assert contrast_ratio(MUTED, bg) >= 4.5


# ---------------------------------------------------------------- input checks


def test_parse_uploaded_log_reads_sample():
    ts, tc = av.parse_uploaded_log(DEMO, "Asia/Kolkata")
    assert len(ts) == len(tc) == 17
    assert np.all(np.diff(ts) > 0)


def test_parse_uploaded_log_explains_missing_column():
    bad = io.BytesIO(b"when,reading\n2024-01-01 00:00,4\n2024-01-01 01:00,5\n")
    with pytest.raises(av.LogInputError) as err:
        av.parse_uploaded_log(bad, "UTC")
    assert "could not read" in err.value.title
    assert "temperature column" in err.value.hint or "time column" in err.value.hint


def test_parse_uploaded_log_explains_non_numeric_temperature():
    bad = io.BytesIO(b"timestamp,temperature_celsius\n2024-01-01 00:00,4\n2024-01-01 01:00,5C\n")
    with pytest.raises(av.LogInputError) as err:
        av.parse_uploaded_log(bad, "UTC")
    assert "numbers" in err.value.hint


def test_parse_uploaded_log_rejects_binary_garbage_without_traceback():
    with pytest.raises(av.LogInputError):
        av.parse_uploaded_log(io.BytesIO(b"\x00\x01\x02\xff\xfe"), "UTC")


@pytest.mark.parametrize(
    "ts, tc, needle",
    [
        ([0.0], [4.0], "at least 2"),
        ([0.0, HOUR, HOUR], [4.0, 4.0, 4.0], "row 4 repeats"),
        ([0.0, 2 * HOUR, HOUR], [4.0, 4.0, 4.0], "goes back in time"),
        ([0.0, HOUR], [4.0, np.nan], "row 3"),
        ([0.0, HOUR], [4.0, 75.0], "outside -30 to 60"),
    ],
)
def test_check_log_messages(ts, tc, needle):
    with pytest.raises(av.LogInputError) as err:
        av.check_log(ts, tc)
    assert needle in str(err.value)


def test_check_log_manual_rows_are_one_based():
    with pytest.raises(av.LogInputError) as err:
        av.check_log([0.0, HOUR], [4.0, np.nan], first_row=1)
    assert "row 2" in str(err.value)


# ---------------------------------------------------------------- derived metrics


def test_time_outside_range_interpolates_crossings():
    ts = np.array([0, 1, 2, 3]) * HOUR
    tc = np.array([4.0, 12.0, 12.0, 4.0])  # crosses 8 °C halfway in and out
    exp = av.time_outside_range(ts, tc)
    assert exp["above_high_h"] == pytest.approx(0.5 + 1.0 + 0.5)
    assert exp["below_low_h"] == 0.0


def test_time_outside_range_cold_and_freezing():
    ts = np.array([0, 2]) * HOUR
    tc = np.array([4.0, -4.0])
    exp = av.time_outside_range(ts, tc)
    assert exp["below_low_h"] == pytest.approx(1.5)  # 2 °C reached at 0.5 h
    assert exp["below_freeze_h"] == pytest.approx(1.0)


@pytest.mark.parametrize(
    "hours, text",
    [(0, "0 h"), (0.25, "15 min"), (1.0, "1 h"), (3 + 1 / 3, "3 h 20 min"), (60, "2.5 days")],
)
def test_format_hours(hours, text):
    assert av.format_hours(hours) == text


def test_segments_table_sorted_by_share():
    segs = [
        dict(start_ts=0, end_ts=HOUR, duration_hours=1, mean_temp_C=4, degradation_fraction=0.1),
        dict(
            start_ts=HOUR,
            end_ts=2 * HOUR,
            duration_hours=1,
            mean_temp_C=14,
            degradation_fraction=0.9,
        ),
    ]
    table = av.segments_table(segs, "UTC")
    assert list(table["Status"]) == ["Above range", "In range"]
    assert table["Share of loss (%)"].iloc[0] == pytest.approx(90.0)
    csv = av.segments_csv(segs, "UTC")
    assert csv.splitlines()[0].startswith("Start,End")
    assert "1970-01-01 00:00:00" in csv.splitlines()[1]  # CSV is in time order


# ---------------------------------------------------------------- report, charts, PDF


@pytest.fixture(scope="module")
def demo_run():
    from core.utils import run_analysis

    ts, tc = av.parse_uploaded_log(DEMO, "Asia/Kolkata")
    result = run_analysis("DPT", ts, tc, n_mc_samples=500)
    return ts, tc, result


def test_build_report_keeps_legacy_keys(demo_run):
    ts, tc, result = demo_run
    opts = av.RunOptions(vaccine_type="DPT", n_mc_samples=500, source_label="demo.csv")
    report = av.build_report(result, opts, ts, tc, threshold=0.8)
    for key in (
        "generated_at",
        "vaccine_type",
        "vaccine_name",
        "decision",
        "confidence",
        "estimated_potency_pct",
        "ci_90",
        "primary_degradation_cause",
        "natural_language_explanation",
        "audit_hash",
        "posterior_summary",
        "mkt_C",
        "data_quality_warnings",
        "freeze_events_count",
    ):
        assert key in report
    assert report["exposure_hours"]["above_8C"] > 9
    assert report["log"]["readings"] == 17
    assert '"decision"' in av.report_json(report)


def test_charts_build(demo_run):
    from web_app.components.charts import potency_distribution_chart, temperature_timeline_chart

    ts, tc, result = demo_run
    fig = temperature_timeline_chart(ts, tc, result["segment_attribution"], tz="Asia/Kolkata")
    names = [t.name for t in fig.data]
    assert "Logger reading" in names and "Above 8 °C" in names
    assert fig.data[0].hovertemplate and "°C" in fig.data[0].hovertemplate
    fig2 = potency_distribution_chart(result["potency_samples"], result["posterior_summary"], 0.8)
    assert len(fig2.data) >= 1
    # A degenerate posterior (all samples equal) must not crash.
    potency_distribution_chart(
        np.full(50, 0.9), {"mean": 0.9, "ci_90_lower": 0.9, "ci_90_upper": 0.9}, 0.8
    )


def test_pdf_with_timeline(demo_run):
    from web_app.pdf_report import generate_pdf_report

    ts, tc, result = demo_run
    report = av.build_report(result, av.RunOptions(vaccine_type="DPT"), ts, tc, threshold=0.8)
    pdf = generate_pdf_report(
        report, timeline={"timestamps": ts, "temperatures": tc, "timezone": "Asia/Kolkata"}
    )
    assert pdf.startswith(b"%PDF") and len(pdf) > 3000
    # A broken timeline is skipped, not fatal.
    assert generate_pdf_report(report, timeline={"timestamps": [1]}).startswith(b"%PDF")


# ---------------------------------------------------------------- the app end to end


@pytest.mark.filterwarnings("ignore")
def test_app_sample_flow_shows_decision():
    pytest.importorskip("streamlit.testing.v1")
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(REPO / "web_app" / "app.py"), default_timeout=120)
    at.run()
    assert not at.exception
    at.radio(key="source_mode").set_value("Try a sample log").run()
    at.selectbox(key="sample_file").set_value("freeze_event.csv").run()
    next(b for b in at.button if b.label.startswith("Analyse")).click().run()
    assert not at.exception
    html = "".join(m.value for m in at.markdown if "<section" in m.value)
    assert 'cg-decision__label">DISCARD<' in html
    assert len(at.tabs) == 5
