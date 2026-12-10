# ColdGuard — Architecture & Developer Reference

## What this is
ColdGuard is a kinetic-Bayesian vaccine potency estimation system for India's
cold chain. Given a temperature log and a vaccine type, it computes remaining
potency with a calibrated 90% confidence interval and outputs a USE/INVESTIGATE/DISCARD
decision with a natural-language explanation.

## Project structure
```
core/           Python scientific engine (Arrhenius, Monte Carlo, decision)
web_app/        Streamlit web application
mobile_app/     React Native / Expo mobile app (Android, offline-first)
simulation/     Synthetic India cold chain scenario generator
validation/     Literature validation and calibration analysis
tests/          pytest test suite (107 tests, all must pass)
notebooks/      Jupyter analysis notebooks (01–05)
data/           raw/ validation/ parameters/ synthetic/
paper/          LaTeX research paper skeleton
docs/           SCIENCE.md  API.md  USER_GUIDE.md  adr/
```

## Running the engine

```bash
# Install deps (or use PYTHONPATH=. to skip install)
pip install numpy scipy pandas plotly streamlit pytest

# Run tests
PYTHONPATH=. pytest tests/ -v

# CLI demo
PYTHONPATH=. python coldguard_cli.py \
    --input data/raw/demo_dpt_power_outage.csv \
    --vaccine DPT

# Web app
PYTHONPATH=. streamlit run web_app/app.py
```

## Key design decisions

Detailed rationales, alternatives considered, and known trade-offs are recorded in
the [Architecture Decision Records (`docs/adr/`)](docs/adr/README.md):

- [ADR 0001: First-order Arrhenius kinetics with trapezoidal integration](docs/adr/0001-first-order-arrhenius-trapezoidal.md)
- [ADR 0002: Monte Carlo over MCMC for the default uncertainty engine](docs/adr/0002-monte-carlo-over-mcmc.md)
- [ADR 0003: Decision thresholds (USE > 0.90, INVESTIGATE > 0.70)](docs/adr/0003-decision-thresholds.md)

### Arrhenius integration (core/arrhenius.py)
Temperature must always be in **Kelvin** (`T_celsius + 273.15`). The trapezoidal
rule averages `k(T)` at the endpoints of each interval. Segment attribution sums
to 1.0 via `degradation_fraction`.

### A parameter derivation (core/vaccine_params.py)
All pre-exponential A values were derived from labeled shelf-life using:
```
k_ref = -ln(min_potency) / shelf_life_hours
A = k_ref / exp(-Ea / (R * T_ref_K))
```
Do **not** change A values without re-running the round-trip test in
`tests/test_arrhenius.py::test_a_round_trip`.

### Monte Carlo RNG (core/bayesian.py)
Uses `np.random.default_rng()` (new-style Generator). Tests that need
reproducibility must pass `rng=np.random.default_rng(seed)` explicitly;
`np.random.seed()` does **not** control this RNG.

### Decision thresholds (core/decision.py)
```
P(potency > threshold) > 0.90  →  USE
P(potency > threshold) > 0.70  →  INVESTIGATE
else                           →  DISCARD
```
Thresholds are vaccine-specific: 80% for most; 67% for OPV.

### Mobile engine (mobile_app/src/engine/arrhenius.js)
Full JavaScript port, 1000 Monte Carlo samples for mobile speed. Uses
Box-Muller for Gaussian sampling (no external RNG library). API mirrors
Python core: `runAnalysis(vaccineType, timestamps, temperatures)`.

## Adding a new vaccine
1. Add entry to `VACCINE_DB` in `core/vaccine_params.py` using `VaccineParams`.
2. Derive A from shelf-life using `derive_A_from_shelf_life()`.
3. Add corresponding entry to `VACCINE_DB` in `mobile_app/src/engine/arrhenius.js`.
4. Add at least one scenario CSV to `data/raw/` and a test in `tests/test_scenarios.py`.

## Known limitations / future work
- Ea values are from published ranges, not independently derived from primary stability data.
- All validation data (`data/validation/*.csv`, 3 of 12 vaccines) is synthetic: model output plus
  noise, labelled `SYNTHETIC` in every row. It only tests that the software runs; real assay data
  from WHO/GPV/98.07 and manufacturer inserts is needed before drawing scientific conclusions.
  The repo's own calibration marks the model `model_adequate=False` on this data.
- Freeze damage is modelled by an exponential freeze accumulator (rate fixed at 0.5 per hour below
  0 degC), which is a placeholder, not a fitted value.
- `simulation/cold_chain_generator.py`: the `logging_gap_*` profile fields are reserved and not yet
  used; generated logs have no gaps.
- `paper/main.tex` is an unfinished draft with `[TODO]` sections.
- The Python, JSON and mobile parameter tables must stay identical (enforced by
  `tests/test_parameter_consistency.py`).
- Mobile app has not been field-tested on actual Android devices.
- Hindi translations (hi.js) need review by a Hindi-speaking health worker.
