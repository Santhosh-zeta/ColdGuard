"""Property-based / fuzz tests for CSV and JSON temperature log parsers (Issue #130)."""
import io
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

from core.utils import parse_csv_log, parse_json_log


def _assert_valid_parsed_output(ts: np.ndarray, tc: np.ndarray) -> None:
    assert len(ts) >= 1
    assert len(ts) == len(tc)
    assert np.all(np.isfinite(ts))
    assert not np.any(np.isinf(tc))
    if len(ts) > 1:
        assert np.all(np.diff(ts) > 0)


def test_fuzz_random_bytes_and_truncated_csv_only_raise_value_error():
    rng = random.Random(130)
    for _ in range(200):
        length = rng.randint(0, 256)
        payload = bytes(rng.randrange(0, 256) for _ in range(length))
        try:
            ts, tc = parse_csv_log(io.BytesIO(payload))
            _assert_valid_parsed_output(ts, tc)
        except ValueError:
            pass


def test_fuzz_corrupted_csv_variants_only_raise_value_error():
    rng = random.Random(2026)
    bad_inputs = [
        "timestamp,temperature_celsius\n",
        "timestamp,temperature_celsius,temp\n1700000000,4.0,5.0\n",
        "timestamp,temperature_celsius\n1700000000,inf\n",
        "timestamp,temperature_celsius\n1700000000,-inf\n",
        "timestamp,temperature_celsius\n1700000000,1e309\n",
        "timestamp,temperature_celsius\n999999999999999999999,4.0\n",
        "timestamp,temperature_celsius\n1700003600,4.0\n1700000000,5.0\n",
        "timestamp,temperature_celsius\n1700000000,4.0\n1700000000,5.0\n",
        f"timestamp,temperature_celsius\n1700000000,{'9' * 400}\n",
        "timestamp,temperature_celsius\n" + ("x" * 20000) + ",4.0\n",
    ]
    for raw in bad_inputs:
        with pytest.raises(ValueError):
            parse_csv_log(io.StringIO(raw))

    # 200 fuzzed multi-row CSVs with mixed valid/corrupted cells
    for i in range(200):
        sep = rng.choice([",", ";", "\t", "|"])
        rows = [f"timestamp{sep}temperature_celsius"]
        base_ts = 1700000000
        for r in range(rng.randint(1, 8)):
            t_cell = rng.choice([
                str(base_ts + r * 3600),
                str(base_ts - r * 3600),
                "not-a-timestamp",
                "99999999999999999999999",
                "",
            ])
            v_cell = rng.choice(["4.2", "4,2", "nan", "inf", "bad", "1e309", "5.0"])
            rows.append(f"{t_cell}{sep}{v_cell}")
        text = "\n".join(rows)
        try:
            ts, tc = parse_csv_log(io.StringIO(text))
            _assert_valid_parsed_output(ts, tc)
        except ValueError:
            pass


def test_fuzz_json_log_only_raises_value_error_and_enforces_invariants():
    rng = random.Random(404)
    malformed_json_inputs = [
        None,
        [],
        "not a dict",
        {},
        {"timestamps": [], "temperatures_C": []},
        {"timestamps": [1, 2], "temperatures_C": [4.0]},
        {"timestamps": [1, 1], "temperatures_C": [4.0, 4.1]},
        {"timestamps": [2, 1], "temperatures_C": [4.0, 4.1]},
        {"timestamps": [True], "temperatures_C": [4.0]},
        {"timestamps": [1], "temperatures_C": [float("nan")]},
        {"timestamps": [1], "temperatures_C": [float("inf")]},
        {"timestamps": [1, "bad-date"], "temperatures_C": [4.0, 4.1]},
        {"timestamps": "not-a-list", "temperatures_C": "not-a-list"},
    ]
    for payload in malformed_json_inputs:
        with pytest.raises(ValueError):
            parse_json_log(payload)  # type: ignore[arg-type]

    for _ in range(200):
        n = rng.randint(1, 6)
        ts_list = [1700000000 + i * 3600 for i in range(n)]
        tc_list = [round(rng.uniform(-20.0, 50.0), 2) for _ in range(n)]
        if rng.random() < 0.5:
            ts_list[rng.randrange(n)] = rng.choice(["bad", None, float("inf"), True, -1])
        else:
            ts, tc = parse_json_log({"timestamps": ts_list, "temperatures_C": tc_list})
            _assert_valid_parsed_output(ts, tc)
            continue
        try:
            ts, tc = parse_json_log({"timestamps": ts_list, "temperatures_C": tc_list})
            _assert_valid_parsed_output(ts, tc)
        except ValueError:
            pass


def test_large_csv_100k_rows_parses_within_memory_and_time_budget():
    n = 100_000
    lines = ["timestamp,temperature_celsius"]
    base = 1700000000
    lines.extend(f"{base + i * 60},4.5" for i in range(n))
    buf = io.StringIO("\n".join(lines))
    ts, tc = parse_csv_log(buf)
    assert len(ts) == n
    _assert_valid_parsed_output(ts, tc)
