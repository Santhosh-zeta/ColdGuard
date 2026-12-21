# ColdGuard architecture and developer reference

ColdGuard estimates the remaining potency of a vaccine from a temperature log. Given a log and a vaccine code, it integrates first-order Arrhenius kinetics over the log, propagates parameter and sensor uncertainty by Monte Carlo sampling, and returns a 90% credible interval, the probability that potency is at or above the vaccine's minimum, and a USE / INVESTIGATE / DISCARD decision with a plain-language explanation.

For the maths see [docs/SCIENCE.md](docs/SCIENCE.md); for the public functions and endpoints see [docs/API.md](docs/API.md).

## Components

```mermaid
graph LR
    subgraph Interfaces
        CLI["coldguard_cli.py"]
        WEB["web_app/ (Streamlit)"]
        API["api/ (FastAPI)"]
    end
    subgraph Engine["core/ (Python)"]
        UTILS["utils.py<br/>parsing · validation · run_analysis"]
        ARR["arrhenius.py<br/>integration · MKT · attribution · freeze"]
        BAY["bayesian.py<br/>Monte Carlo · posterior summary"]
        DEC["decision.py<br/>decision · explanation · audit hash"]
        PAR["vaccine_params.py<br/>VACCINE_DB"]
        EXP["export.py<br/>DHIS2 payload"]
    end
    MOB["mobile_app/ (React Native)<br/>src/engine/arrhenius.js: JS port"]
    CLI --> UTILS
    WEB --> UTILS
    API --> UTILS
    API --> EXP
    UTILS --> ARR --> BAY --> DEC
    PAR --> ARR
```

| Path | Role |
|------|------|
| `core/` | The scientific engine. Pure Python on NumPy, SciPy and pandas; no I/O beyond parsing. Typed and checked by mypy. |
| `coldguard_cli.py` | CLI, installed as `coldguard`: analysis, `--validate-only` / `validate`, JSON output. |
| `web_app/` | Streamlit app (`app.py`), input, results and chart components, and the ReportLab PDF report. |
| `api/main.py` | FastAPI service: `/analyse`, `/batch-analyse`, `/export/dhis2`, `/vaccines`, `/health` and the `/jobs` routes. |
| `api/jobs.py` | In-memory async job queue behind `/jobs` (process or thread pool, TTL, active-job limit). |
| `mobile_app/` | Expo / React Native Android app with its own JS engine (`src/engine/`) and translations (`src/i18n/`). Runs fully offline. |
| `simulation/` | Synthetic India cold-chain profiles (District, PHC, Outreach) and a ColdGuard vs MKT vs VVM protocol comparison. |
| `validation/` | Literature validation and calibration analysis (coverage, RMSE, Bland-Altman). |
| `data/` | `raw/` scenario logs used by tests and demos, `validation/` synthetic stability data, `parameters/vaccine_arrhenius_db.json`. |
| `notebooks/` | Exploration, parameter derivation, validation, simulation study, paper figures (01 to 05). |
| `paper/` | LaTeX draft (`main.tex`) and bibliography. |
| `tests/` | pytest suite (about 240 tests): engine, decision, Hypothesis properties, API, jobs, CLI, parsing, export, PDF, i18n, golden scenarios, parameter consistency. |
| `scripts/check_no_hidden_code.py` | Supply-chain guard run in CI (long lines, hidden Unicode, install hooks, `eval`). |
| `docs/adr/` | Architecture Decision Records. |

## Running it

```bash
pip install -e ".[web,api,dev]"
PYTHONPATH=. python -m pytest tests/ -q
coldguard --input data/raw/demo_dpt_power_outage.csv --vaccine DPT --seed 42
streamlit run web_app/app.py
uvicorn api.main:app --reload
```

[CONTRIBUTING.md](CONTRIBUTING.md#the-checks-ci-runs) lists every check CI runs.

## The analysis pipeline

`core.utils.run_analysis(vaccine_type, timestamps, temperatures_C, initial_potency=1.0, n_mc_samples=5000, logger_accuracy_C=0.5, rng=None, seed=None)` is the single entry point that every Python interface calls:

1. **Validate.** An unknown vaccine, mismatched lengths, fewer than two readings, non-finite values, or timestamps that are not strictly increasing raise `ValueError` (the API turns this into 422). `validate_temperature_log` adds warnings for values outside −30 to 60 °C and gaps over 4 hours. `detect_freeze_events` and `detect_logging_gaps` report freeze readings (below 0 °C) and gaps, by reading index.
2. **Point estimate.** `integrate_degradation` applies the trapezoidal rule to `k(T)` with the nominal `Ea` and `A`; potency is `initial_potency · exp(−D)`. `compute_mkt` gives the time-weighted Mean Kinetic Temperature as a baseline, and `compute_segment_attribution` splits `D` by interval.
3. **Freeze damage.** For freeze-sensitive vaccines, `compute_freeze_damage_fraction` multiplies potency by `exp(−0.5 · h)`, where `h` is the total length in hours of log intervals with at least one reading below 0 °C.
4. **Monte Carlo.** `monte_carlo_potency_distribution` draws `Ea ~ Normal`, `log A ~ Normal` and per-reading logger noise `~ Normal(0, logger_accuracy_C)`, vectorised in chunks so memory does not grow with samples × readings.
5. **Summary.** `compute_posterior_summary` returns mean, median, std, 90% and 95% intervals, and `prob_above_threshold = P(potency ≥ min_potency_threshold)`.
6. **Decision.** `make_decision` maps the probability to a decision, writes the explanation and computes the audit hash.

The result dict also carries `mkt_potency_estimate`, `freeze_damage_retention`, `potency_samples` and the `seed` that was used.

## Invariants and design decisions

The reasoning, alternatives and trade-offs are recorded in the [ADRs](docs/adr/README.md):

- [ADR 0001: First-order Arrhenius kinetics with trapezoidal integration](docs/adr/0001-first-order-arrhenius-trapezoidal.md)
- [ADR 0002: Monte Carlo over MCMC for the default uncertainty engine](docs/adr/0002-monte-carlo-over-mcmc.md)
- [ADR 0003: Decision thresholds (USE > 0.90, INVESTIGATE > 0.70)](docs/adr/0003-decision-thresholds.md)

Rules that code changes must keep:

- **Kelvin inside `core/`.** Convert with `T_celsius + 273.15` at the boundary; never mix units inside a function.
- **`A` is derived, not chosen.** Every pre-exponential factor comes from the labelled shelf life:

  ```
  k_ref = −ln(min_potency) / shelf_life_hours
  A     = k_ref / exp(−Ea / (R · T_ref_K))
  ```

  Use `derive_A_from_shelf_life()`. `tests/test_arrhenius.py::test_derive_A_from_shelf_life_round_trip` checks the round trip.
- **One parameter table, three copies.** `core/vaccine_params.py`, `data/parameters/vaccine_arrhenius_db.json` and `mobile_app/src/engine/arrhenius.js` must hold identical values; `tests/test_parameter_consistency.py` enforces it. A single source of truth is tracked in [#70](https://github.com/Santhosh-zeta/ColdGuard/issues/70).
- **One freeze threshold.** `FREEZE_THRESHOLD_C = 0.0` in `core/vaccine_params.py` is used by both freeze-event detection and freeze-damage accounting.
- **Decision rule.** With `P = P(potency ≥ threshold)` for the vaccine's own threshold (0.80 for most vaccines, 0.67 for OPV):

  ```
  P > 0.90  →  USE
  P > 0.70  →  INVESTIGATE
  otherwise →  DISCARD
  ```

  If the log has an unmonitored gap longer than `MAX_UNMONITORED_GAP_HOURS` (24 h, in `core/decision.py`), a USE is downgraded to INVESTIGATE and the explanation says why.
- **Reproducible by default.** `run_analysis` uses a `numpy.random.Generator`. With no `seed` or `rng`, a seed is derived from a hash of the inputs, so the same log always gives the same output, and the seed is returned. `np.random.seed()` has no effect on it.
- **The audit hash** is SHA-256 over the posterior summary plus the vaccine name and the decision. Changing what goes into it changes every stored hash, so treat that as a breaking change.
- **No sensitive data in logs or job records.** Internal errors are logged server-side and clients get a generic message. Never add CSV contents, labels, facility identifiers or temperatures to log messages, metric labels or job metadata. Job records live only in memory until their TTL expires. See the privacy rule in [CONTRIBUTING.md](CONTRIBUTING.md#privacy-no-patient-or-facility-data).

## The mobile engine

`mobile_app/src/engine/arrhenius.js` is a hand-written port of the Python engine so the app can run with no network. It exports `VACCINE_DB`, `arrheniusK`, `integrateDegradation`, `computeFreezeDamageFraction`, `monteCarloSamples`, `computePosteriorSummary` and `makeDecision`; the processing screen chains the last three with 1,000 samples. Known differences from the Python engine today:

- it uses `Math.random` with a Box-Muller transform, so results are not seeded and vary slightly from run to run;
- there is no long-gap cap on USE;
- it draws 1,000 samples instead of 5,000.

Any change to the maths or decision logic in `core/` must be mirrored in the JS port in the same PR.

## Adding a vaccine

See [CONTRIBUTING.md](CONTRIBUTING.md#add-a-vaccine). In short: a sourced `VaccineParams` entry in `core/vaccine_params.py` with `A` from `derive_A_from_shelf_life()`, the same values in the JSON and JS tables, the name in every i18n file, a scenario CSV in `data/raw/` and a test in `tests/test_scenarios.py`.

## Known limitations

- `Ea` values are taken from published ranges, not derived independently from primary stability data ([#20](https://github.com/Santhosh-zeta/ColdGuard/issues/20)).
- All validation data in `data/validation/` (3 of 12 vaccines) is synthetic: model output plus noise, labelled `SYNTHETIC` in every row. It shows that the software runs; real assay data is needed before drawing scientific conclusions ([#4](https://github.com/Santhosh-zeta/ColdGuard/issues/4)). The repository's own calibration marks the model `model_adequate=False` on this data.
- For vaccines whose reference temperature is far from the storage temperature (OPV, Rotavirus), the posterior mean falls well below the point estimate ([#142](https://github.com/Santhosh-zeta/ColdGuard/issues/142)).
- Freeze damage uses a fixed placeholder rate of 0.5 per hour below 0 °C, not a fitted dose-response model ([#78](https://github.com/Santhosh-zeta/ColdGuard/issues/78)).
- `Ea` and `log A` are sampled independently; their correlation is not modelled ([#77](https://github.com/Santhosh-zeta/ColdGuard/issues/77)).
- The 0.90 / 0.70 cut-offs are not yet calibrated against the cost of a wrong decision ([#79](https://github.com/Santhosh-zeta/ColdGuard/issues/79)).
- The degradation integral interpolates across logging gaps; a worst-case gap policy is tracked in [#72](https://github.com/Santhosh-zeta/ColdGuard/issues/72).
- In `simulation/cold_chain_generator.py`, the `logging_gap_*` profile fields are reserved and unused, so generated logs have no gaps.
- The async job store is per process: with more than one Uvicorn worker, or after a restart, `GET /jobs/{id}` returns 404.
- The API has no authentication or rate limiting ([#76](https://github.com/Santhosh-zeta/ColdGuard/issues/76)).
- `paper/main.tex` is an unfinished draft with `[TODO]` sections ([#99](https://github.com/Santhosh-zeta/ColdGuard/issues/99)).
- The mobile app has not been field-tested on Android devices, and the Hindi strings need review by a Hindi-speaking health worker ([#65](https://github.com/Santhosh-zeta/ColdGuard/issues/65)).
