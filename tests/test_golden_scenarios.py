"""Golden regression tests: the expected decision for every bundled scenario.

Each expectation below was worked out from the scenario's temperature profile
and the vaccine's stability data in core/vaccine_params.py, not copied from
the current output. A change to the kinetics, the Monte Carlo layer or the
decision thresholds that flips one of these rows should be a deliberate,
reviewed change.

Rate ratios quoted in the comments are k(T) / k(5 °C) at the mean Ea,
exp(Ea / R * (1/278.15 - 1/T)). For example, DPT (Ea 83 kJ/mol) degrades
about 3.5x faster at 15 °C, 6x at 20 °C, 11x at 25 °C and 33x at 35 °C, so even
a day at 25 °C uses only about 11 days of a 2-year shelf life.
"""

from pathlib import Path

import pytest

from core.decision import Decision
from core.utils import parse_csv_log, run_analysis

DATA_DIR = Path(__file__).parent.parent / "data" / "raw"

SEED = 42
N_SAMPLES = 2_000

USE, DISCARD = Decision.USE, Decision.DISCARD

# Sampling Ea and ln(A) independently inflates the spread of k far from the
# reference temperature, so these rows currently come out INVESTIGATE. strict=True
# makes them fail loudly once that is fixed, so the marker gets removed.
ISSUE_142 = pytest.mark.xfail(
    reason="#142: independent Ea / ln(A) sampling widens the OPV posterior",
    strict=True,
)

GOLDEN = [
    # 7 days at 3.4-4.9 °C, inside 2-8 °C: about 1% of DPT's 2-year shelf life.
    ("normal_cold_storage.csv", "DPT", USE),
    # 4 h at ~15 °C is about 15 h-equivalent at 5 °C (3.5x rate): negligible.
    ("brief_excursion_15c.csv", "DPT", USE),
    # 24 h at ~25 °C is about 11 days-equivalent (11x rate), under 1% loss.
    ("extended_excursion_25c.csv", "DPT", USE),
    # 6 h at 12 °C + 3 h at 18 °C + 8 h at 14 °C: about 2 days-equivalent in total.
    ("multiple_excursions.csv", "DPT", USE),
    # Never below 0 °C (min 0.4 °C), so no freeze damage for a freeze-sensitive vaccine.
    ("near_freeze.csv", "DPT", USE),
    # Same profile for a lyophilised, freeze-tolerant vaccine: plain 2-8 °C storage.
    ("near_freeze.csv", "BCG", USE),
    # The 8 h gap sits between ~4 °C readings; a gap is a data-quality warning, not heat.
    ("logging_gap.csv", "DPT", USE),
    # Ramp to 22 °C and back over 8 h: about 1 day-equivalent (up to 8x rate).
    ("transport_scenario.csv", "DPT", USE),
    # 3 h at ~35 °C is about 4 days-equivalent for heat-stable DPT (33x rate).
    ("outreach_scenario.csv", "DPT", USE),
    # OPV is the most heat-labile vaccine (~110x rate at 35 °C), yet 3 h costs ~8% of
    # its 6-month shelf life: mean potency ~96% against a 67% threshold.
    pytest.param("outreach_scenario.csv", "OPV", USE, marks=ISSUE_142),
    # ~2-3 h at -5 °C for aluminium-adjuvanted DPT: WHO says discard vaccine that froze.
    ("freeze_event.csv", "DPT", DISCARD),
    # HepB is also freeze-sensitive (adsorbed antigen), so the same freeze means discard.
    ("freeze_event.csv", "HepB", DISCARD),
    # BCG is lyophilised and not damaged by freezing; the rest of the log is 2-8 °C.
    ("freeze_event.csv", "BCG", USE),
    # 48 h at ~20 °C is about 12 days-equivalent for DPT (6x rate): under 1% loss.
    ("worst_case.csv", "DPT", USE),
    # Same 48 h for OPV (12x rate) is ~13% of its 6-month shelf life: ~94% vs a 67% threshold.
    pytest.param("worst_case.csv", "OPV", USE, marks=ISSUE_142),
    # 12 h at 8-14 °C during a power cut is about 1.5 days-equivalent at 5 °C.
    ("demo_dpt_power_outage.csv", "DPT", USE),
    # 54 h at 4.7-5.3 °C: textbook 2-8 °C storage for each vaccine's own scenario.
    ("je_normal_storage.csv", "JE", USE),
    ("mena_normal_storage.csv", "MenA", USE),
    ("typhoid_normal_storage.csv", "Typhoid", USE),
    ("yf_normal_storage.csv", "YF", USE),
]


def _row(entry):
    return tuple(entry.values) if hasattr(entry, "values") else entry


ROWS = [_row(entry) for entry in GOLDEN]


@pytest.mark.parametrize(
    "csv,vaccine,expected",
    GOLDEN,
    ids=[f"{csv[:-4]}-{vaccine}" for csv, vaccine, _ in ROWS],
)
def test_golden_decision(csv, vaccine, expected):
    ts, temps = parse_csv_log(DATA_DIR / csv)
    result = run_analysis(vaccine, ts, temps, n_mc_samples=N_SAMPLES, seed=SEED)
    out = result["decision_output"]
    assert out.decision is expected, (
        f"{csv} / {vaccine}: expected {expected.value}, got {out.decision.value} "
        f"(P(potency > threshold) = {out.confidence:.3f}, "
        f"mean potency {out.estimated_potency_pct:.1f}%)"
    )


def test_every_bundled_scenario_has_a_golden_row():
    # A new CSV in data/raw/ must come with a reviewed expectation here.
    bundled = {p.name for p in DATA_DIR.glob("*.csv")}
    covered = {csv for csv, _, _ in ROWS}
    assert bundled == covered, (
        f"missing: {sorted(bundled - covered)}, unknown: {sorted(covered - bundled)}"
    )


@pytest.mark.parametrize("csv", ["freeze_event.csv", "near_freeze.csv", "worst_case.csv"])
def test_freeze_sensitive_scenarios_use_two_vaccines(csv):
    vaccines = {vaccine for name, vaccine, _ in ROWS if name == csv}
    assert len(vaccines) >= 2, f"{csv} needs at least two vaccines, has {sorted(vaccines)}"
