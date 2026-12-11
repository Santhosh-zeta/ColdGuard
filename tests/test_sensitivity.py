"""Tests for core.sensitivity — Sobol global sensitivity analysis (Issue #131)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.sensitivity import compute_sobol_indices, summarize_scenario_sensitivities
from core.utils import parse_csv_log
from core.vaccine_params import VACCINE_DB

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "raw")


def test_sobol_indices_are_deterministic_and_bounded():
    ts, tc = parse_csv_log(os.path.join(DATA_DIR, "extended_excursion_25c.csv"))
    dpt = VACCINE_DB["DPT"]

    res1 = compute_sobol_indices(ts, tc, dpt, n_base=128, seed=42)
    res2 = compute_sobol_indices(ts, tc, dpt, n_base=128, seed=42)

    assert res1 == res2
    assert [r.rank for r in res1] == [1, 2, 3, 4]
    for r in res1:
        assert 0.0 <= r.first_order <= 1.0
        assert 0.0 <= r.total_order <= 1.0


def test_ea_dominates_non_freezing_excursion_sensitivity():
    ts, tc = parse_csv_log(os.path.join(DATA_DIR, "extended_excursion_25c.csv"))
    res = compute_sobol_indices(ts, tc, VACCINE_DB["OPV"], n_base=256, seed=42)

    assert res[0].parameter == "Ea"
    assert res[0].total_order > 0.80
    freeze_res = next(r for r in res if r.parameter == "freeze_retention")
    assert freeze_res.total_order == 0.0


def test_freeze_retention_dominates_freeze_event_for_freeze_sensitive_vaccine():
    summary = summarize_scenario_sensitivities(
        [
            ("normal", os.path.join(DATA_DIR, "normal_cold_storage.csv")),
            ("freeze", os.path.join(DATA_DIR, "freeze_event.csv")),
        ],
        VACCINE_DB["DPT"],
        n_base=256,
        seed=42,
    )

    normal_freeze = next(r for r in summary["normal"] if r.parameter == "freeze_retention")
    assert normal_freeze.total_order == 0.0

    assert summary["freeze"][0].parameter == "freeze_retention"
    assert summary["freeze"][0].total_order > 0.80
