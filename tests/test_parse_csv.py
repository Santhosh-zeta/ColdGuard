"""parse_csv_log must cope with the exports real loggers and spreadsheets produce."""
import io
import time
import warnings
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pytest

from core.utils import parse_csv_log

HEADER = "timestamp,temperature_celsius"
ROWS = [("2024-01-01T00:00:00", "5.2"), ("2024-01-01T01:00:00", "5.5"), ("2024-01-01T02:00:00", "6.0")]
EXPECTED = [5.2, 5.5, 6.0]


def make(sep=",", decimal=".", bom=False, newline="\n", header=HEADER):
    lines = [header.replace(",", sep)]
    lines += [f"{t}{sep}{v.replace('.', decimal)}" for t, v in ROWS]
    text = newline.join(lines) + newline
    return ("﻿" + text) if bom else text


def parse_text(text, encoding="utf-8", tmp_path=None, name="log.csv"):
    path = tmp_path / name
    path.write_bytes(text.encode(encoding))
    return parse_csv_log(path)


@pytest.mark.parametrize("kwargs", [
    {},                                   # comma + dot, as before
    {"sep": ";"},                         # semicolon (European / Excel locale)
    {"sep": ";", "decimal": ","},         # semicolon + decimal comma
    {"sep": "\t"},                        # tab-separated
    {"sep": "|"},                         # pipe-separated
    {"bom": True},                        # UTF-8 BOM
    {"sep": ";", "decimal": ",", "bom": True},
    {"newline": "\r\n"},                  # Windows line endings
    {"sep": ";", "decimal": ",", "newline": "\r\n"},
], ids=lambda k: "-".join(f"{a}={b!r}" for a, b in k.items()) or "plain")
def test_file_variants(tmp_path, kwargs):
    ts, tc = parse_text(make(**kwargs), tmp_path=tmp_path)
    assert len(ts) == 3
    assert np.allclose(tc, EXPECTED)
    assert np.all(np.diff(ts) == 3600)


@pytest.mark.parametrize("kwargs", [{}, {"sep": ";", "decimal": ","}, {"bom": True}])
def test_in_memory_input_works(kwargs):
    """The batch API passes io.StringIO; reading the source twice would break it."""
    ts, tc = parse_csv_log(io.StringIO(make(**kwargs)))
    assert np.allclose(tc, EXPECTED)
    ts, tc = parse_csv_log(io.BytesIO(make(**kwargs).encode("utf-8")))
    assert np.allclose(tc, EXPECTED)


def test_fahrenheit_sample():
    samples = Path(__file__).resolve().parents[1] / "data" / "raw" / "parser_samples"
    with pytest.warns(UserWarning, match="Fahrenheit.*Celsius") as caught:
        ts, tc = parse_csv_log(samples / "fahrenheit.csv")
    assert len(caught) == 1
    np.testing.assert_array_equal(ts, [0, 3600, 7200])
    np.testing.assert_allclose(tc, [0.0, 5.0, 7.5])


@pytest.mark.parametrize(
    "header",
    [
        "temp_f",
        "Temperature F",
        "temperature_fahrenheit",
        "Probe (°F)",
        "Temp (F)",
        "temperature_degF",
    ],
)
def test_fahrenheit_with_decimal_commas_and_missing_reading(header):
    data = f"ts;{header}\n0;30,2\n3600;\n7200;41,0\n"
    with pytest.warns(UserWarning, match="Fahrenheit.*Celsius") as caught:
        _, tc = parse_csv_log(io.BytesIO(data.encode("cp1252")))
    assert len(caught) == 1
    np.testing.assert_allclose(tc, [-1.0, np.nan, 5.0])


@pytest.mark.parametrize(
    "header",
    [
        "temperature_celsius,temp_f",
        "temp_floor,extra",
        "temp_c,Probe (°F)",
        "Temp (C),Temp (F)",
        "temperature_degC,temperature_degF",
    ],
)
def test_celsius_readings_are_unchanged_without_warnings(header):
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        _, tc = parse_csv_log(io.StringIO(f"ts,{header}\n0,5,41\n3600,6,42.8\n"))
    np.testing.assert_array_equal(tc, [5.0, 6.0])


def test_temperature_celsius_overrides_earlier_fahrenheit_column():
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        _, tc = parse_csv_log(io.StringIO("ts,temp_f,temperature_celsius\n0,41,7\n"))
    np.testing.assert_array_equal(tc, [7.0])


def test_first_matching_column_wins_without_temperature_celsius():
    with pytest.warns(UserWarning, match="Fahrenheit.*Celsius"):
        _, tc = parse_csv_log(io.StringIO("ts,temp_f,temp_c\n0,41,7\n"))
    np.testing.assert_array_equal(tc, [5.0])


def test_windows_cp1252_encoding(tmp_path):
    text = make(header="Time,Température").replace("Time", "timestamp")
    ts, tc = parse_text(text, encoding="cp1252", tmp_path=tmp_path)
    assert np.allclose(tc, EXPECTED)


def test_unix_timestamps_and_decimal_comma(tmp_path):
    text = "ts;temp_c\n1704067200;5,2\n1704070800;5,5\n"
    ts, tc = parse_text(text, tmp_path=tmp_path)
    assert list(ts) == [1704067200.0, 1704070800.0]
    assert np.allclose(tc, [5.2, 5.5])


def test_blank_reading_becomes_nan_not_an_error(tmp_path):
    text = "timestamp;temperature_celsius\n0;4,0\n3600;\n7200;5,0\n"
    ts, tc = parse_text(text, tmp_path=tmp_path)
    assert np.isnan(tc[1]) and tc[0] == 4.0 and tc[2] == 5.0


def test_missing_columns_lists_what_was_found(tmp_path):
    with pytest.raises(ValueError, match=r"Cannot find timestamp column.*Found columns: \['other_col', 'temperature_celsius'\]"):
        parse_text("other_col,temperature_celsius\nfoo,20.5\n", tmp_path=tmp_path)
    with pytest.raises(ValueError, match=r"Cannot find temperature column.*Found columns: \['timestamp', 'other_col'\]"):
        parse_text("timestamp,other_col\n2024-01-01T00:00:00,foo\n", tmp_path=tmp_path)


def test_single_column_file_is_a_clear_error(tmp_path):
    with pytest.raises(ValueError, match="Found columns"):
        parse_text("just_one_column\n1\n2\n", tmp_path=tmp_path)


def test_non_numeric_temperature_names_the_row(tmp_path):
    with pytest.raises(ValueError, match=r"'abc' in row 2"):
        parse_text("timestamp,temperature_celsius\n2024-01-01T00:00:00,5.0\n2024-01-01T01:00:00,abc\n", tmp_path=tmp_path)


def test_empty_file_is_a_value_error(tmp_path):
    with pytest.raises(ValueError):
        parse_text("", tmp_path=tmp_path)


def test_naive_timestamps_ignore_tz_env_and_default_to_kolkata(tmp_path, monkeypatch):
    csv_text = "timestamp,temperature_celsius\n2024-07-01T08:00:00,5.0\n2024-07-01T09:00:00,5.5\n"
    path = tmp_path / "naive.csv"
    path.write_text(csv_text, encoding="utf-8")

    try:
        monkeypatch.setenv("TZ", "UTC")
        if hasattr(time, "tzset"):
            time.tzset()
        ts_under_utc, _ = parse_csv_log(path)

        monkeypatch.setenv("TZ", "America/New_York")
        if hasattr(time, "tzset"):
            time.tzset()
        ts_under_ny, _ = parse_csv_log(path)
    finally:
        monkeypatch.undo()
        if hasattr(time, "tzset"):
            time.tzset()

    expected_first = datetime(2024, 7, 1, 8, 0, tzinfo=ZoneInfo("Asia/Kolkata")).timestamp()
    assert np.allclose(ts_under_utc, ts_under_ny)
    assert ts_under_utc[0] == pytest.approx(expected_first)

    ts_explicit_ny, _ = parse_csv_log(path, tz="America/New_York")
    expected_ny = datetime(2024, 7, 1, 8, 0, tzinfo=ZoneInfo("America/New_York")).timestamp()
    assert ts_explicit_ny[0] == pytest.approx(expected_ny)


def test_explicit_offsets_are_unaffected_by_tz(tmp_path, monkeypatch):
    csv_text = (
        "timestamp,temperature_celsius\n"
        "2024-07-01T08:00:00Z,5.0\n"
        "2024-07-01T14:30:00+05:30,5.5\n"
    )
    path = tmp_path / "offsets.csv"
    path.write_text(csv_text, encoding="utf-8")

    try:
        monkeypatch.setenv("TZ", "America/New_York")
        if hasattr(time, "tzset"):
            time.tzset()
        ts_ist, _ = parse_csv_log(path, tz="Asia/Kolkata")
        ts_la, _ = parse_csv_log(path, tz="America/Los_Angeles")
    finally:
        monkeypatch.undo()
        if hasattr(time, "tzset"):
            time.tzset()

    assert np.allclose(ts_ist, ts_la)
    assert ts_ist[0] == pytest.approx(datetime.fromisoformat("2024-07-01T08:00:00+00:00").timestamp())
    assert ts_ist[1] == pytest.approx(datetime.fromisoformat("2024-07-01T14:30:00+05:30").timestamp())


def test_invalid_tz_raises_value_error(tmp_path):
    path = tmp_path / "log.csv"
    path.write_text("timestamp,temperature_celsius\n2024-01-01T00:00:00,5.0\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Unknown timezone"):
        parse_csv_log(path, tz="Not/A_Real_Zone")


def test_duplicate_temperature_columns_use_first(tmp_path):
    f = tmp_path / "dup.csv"
    f.write_text("timestamp,temp,temperature\n0,5,99\n3600,6,99\n")
    ts, temps = parse_csv_log(f)
    assert list(temps) == [5.0, 6.0]


@pytest.mark.parametrize("bad_tz", ["a" * 300, "Asia/" + "x" * 5000])
def test_overlong_tz_raises_value_error_without_leaking_paths(tmp_path, bad_tz):
    # ZoneInfo raises OSError ("File name too long") for these keys; that must
    # surface as the usual ValueError, not an OSError naming the tzdata path.
    path = tmp_path / "log.csv"
    path.write_text("timestamp,temperature_celsius\n2024-01-01T00:00:00,5.0\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Unknown timezone") as excinfo:
        parse_csv_log(path, tz=bad_tz)
    assert "site-packages" not in str(excinfo.value)


@pytest.mark.parametrize("header", [
    "timestamp,temp_alarm,temperature_celsius",
    "timestamp,attempt,temperature_celsius",
    "timestamp,Temp Alarm,Temperature Celsius",
])
def test_documented_temperature_column_wins_over_earlier_temp_like_column(tmp_path, header):
    # An earlier column whose name only contains "temp" used to be analysed
    # instead of the real temperature column: a silent wrong answer.
    f = tmp_path / "log.csv"
    f.write_text(f"{header}\n0,1,5.0\n3600,0,6.0\n", encoding="utf-8")
    _, temps = parse_csv_log(f)
    assert list(temps) == [5.0, 6.0]


def test_naive_timestamps_across_dst_fall_back_stay_increasing(tmp_path):
    # Europe/London repeats 01:00-02:00 on 2026-10-25. A logger writing local
    # wall-clock time records that hour twice; the log used to be rejected as
    # having duplicate timestamps.
    rows = ["00:30", "01:00", "01:30", "01:00", "01:30", "02:00"]
    f = tmp_path / "dst.csv"
    f.write_text(
        "timestamp,temperature_celsius\n"
        + "".join(f"2026-10-25T{hhmm}:00,5.0\n" for hhmm in rows),
        encoding="utf-8",
    )
    ts, _ = parse_csv_log(f, tz="Europe/London")
    assert np.all(np.diff(ts) > 0)
    assert np.allclose(np.diff(ts), 1800.0)


def test_genuine_duplicate_naive_timestamps_are_not_shifted(tmp_path):
    f = tmp_path / "dup.csv"
    f.write_text(
        "timestamp,temperature_celsius\n2024-07-01T08:00:00,5\n2024-07-01T08:00:00,5\n",
        encoding="utf-8",
    )
    ts, _ = parse_csv_log(f)
    assert ts[0] == ts[1]


def test_parse_csv_text_matches_parse_csv_log_and_never_reads_paths(tmp_path):
    """CSV received over the network goes through parse_csv_text, which treats
    its input only as CSV content, never as a file path."""
    from core.utils import parse_csv_log, parse_csv_text

    text = "\ufefftimestamp,temperature_celsius\n2024-09-01 08:00:00,4.2\n2024-09-01 09:00:00,5.1\n"
    f = tmp_path / "log.csv"
    f.write_text(text, encoding="utf-8")
    ts_a, temps_a = parse_csv_text(text)
    ts_b, temps_b = parse_csv_log(f)
    assert list(ts_a) == list(ts_b)
    assert list(temps_a) == list(temps_b)
    with pytest.raises(ValueError):
        parse_csv_text(str(f))  # a path string is just bad CSV, not a file to open
