<div align="center">

# ColdGuard

**Estimate whether a vaccine is still potent after a cold-chain temperature excursion, and say how sure the estimate is.**

*Don't discard vaccines that are still potent. Don't administer ones that aren't.*

[![CI](https://github.com/Santhosh-zeta/ColdGuard/actions/workflows/test.yml/badge.svg)](https://github.com/Santhosh-zeta/ColdGuard/actions/workflows/test.yml)
[![Lint](https://github.com/Santhosh-zeta/ColdGuard/actions/workflows/lint.yml/badge.svg)](https://github.com/Santhosh-zeta/ColdGuard/actions/workflows/lint.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3b82f6.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-22c55e.svg)](LICENSE)
[![Good first issues](https://img.shields.io/github/issues/Santhosh-zeta/ColdGuard/good%20first%20issue?label=good%20first%20issues&color=7057ff)](https://github.com/Santhosh-zeta/ColdGuard/labels/good%20first%20issue)

[à¤¹à¤¿à¤¨à¥à¤¦à¥€](README.hi.md) Â· [User guide](docs/USER_GUIDE.md) Â· [Science](docs/SCIENCE.md) Â· [API](docs/API.md) Â· [Architecture](ARCHITECTURE.md) Â· [Contributing](CONTRIBUTING.md) Â· [Changelog](CHANGELOG.md)

**[Try it live â†’ coldguard-alpha.vercel.app](https://coldguard-alpha.vercel.app)**

<img src="docs/images/demo-web.gif" alt="Demo: pick an example log on the hosted web app and get an INVESTIGATE decision with a potency gauge, key numbers, a 90% interval and a temperature chart" width="720"/>

<sub>The hosted web app analysing the <code>extended_excursion_25c.csv</code> sample for Oral Polio Vaccine.</sub>

</div>

> [!WARNING]
> **Research prototype, not a medical device.** ColdGuard is not certified for clinical or regulatory use and must not replace your immunisation programme's SOPs, the Vaccine Vial Monitor (VVM) or a qualified cold-chain officer's judgement.
>
> - The validation data in `data/validation/` is **synthetic** (model output plus noise). Real published stability data is the biggest gap ([#4](https://github.com/Santhosh-zeta/ColdGuard/issues/4), [#20](https://github.com/Santhosh-zeta/ColdGuard/issues/20)).
> - Known modelling limitations are tracked in the open, for example the posterior mean falling well below the point estimate for OPV and Rotavirus ([#142](https://github.com/Santhosh-zeta/ColdGuard/issues/142)).
> - If you have a pharmacy, statistics or cold-chain background, a review of the science is as valuable as code.

> [!IMPORTANT]
> **v0.2.0 is a security release.** If you cloned or forked before 2026-12-10, read [UPGRADING.md](UPGRADING.md) and re-sync before running anything in `mobile_app/`.

---

## The problem

India's Universal Immunisation Programme delivers hundreds of millions of doses a year through a cold chain that runs from national stores to village outreach sessions. Temperature excursions happen at every tier: power cuts, warm ice packs, transport delays.

When a logger alarms, staff usually have poor options:

| Response | What goes wrong |
|----------|-----------------|
| Discard on any alarm | Potent vaccine is destroyed, stock runs short, sessions are cancelled |
| Use it anyway | A child may receive an under-potent dose and stay unprotected |
| Read the VVM only | Binary, conservatively calibrated, says nothing about how uncertain it is |

ColdGuard turns the temperature log into a potency estimate with a credible interval, and a **USE / INVESTIGATE / DISCARD** recommendation with a plain-language reason.

## How it works

```mermaid
flowchart TD
    A(["Temperature log<br/>CSV Â· JSON Â· manual entry"]) --> B["Validate input<br/>ordering Â· range Â· gaps Â· freeze events"]
    B --> C["Arrhenius integration<br/>k(T) = AÂ·exp(âˆ’Ea / RT), trapezoidal rule"]
    C --> D["Monte Carlo<br/>sample Ea, A and sensor noise"]
    D --> E["Posterior<br/>mean Â· 90% interval Â· P(potency â‰¥ threshold)"]
    E --> F{"Decision"}
    F -->|"P > 0.90"| G(["USE"])
    F -->|"0.70 < P â‰¤ 0.90"| H(["INVESTIGATE"])
    F -->|"P â‰¤ 0.70"| I(["DISCARD"])
    E --> J["Explanation Â· segment attribution Â· SHA-256 audit hash"]
```

Vaccine degradation is modelled as first-order Arrhenius kinetics. For a discrete log:

$$P_{\text{remaining}} = \exp\left(-\sum_{i} \frac{k(T_i) + k(T_{i+1})}{2} \cdot \Delta t_i\right), \qquad k(T) = A \cdot e^{-E_a / RT}$$

Uncertainty in the activation energy $E_a$, the pre-exponential factor $A$ and the logger reading is propagated by Monte Carlo sampling. The threshold is the vaccine's own minimum potency (80% for most, 67% for OPV). Freeze-sensitive vaccines also get a freeze-damage term, and a log with an unmonitored gap longer than 24 hours is never given an automatic USE. The full derivation is in [docs/SCIENCE.md](docs/SCIENCE.md); design choices are recorded as [ADRs](docs/adr/README.md).

## Quick start

**Try it in the browser:** [coldguard-alpha.vercel.app](https://coldguard-alpha.vercel.app) (upload a log or pick a sample; see [docs/DEPLOY.md](docs/DEPLOY.md)).

To run it yourself you need Python 3.11 or newer. A virtual environment is recommended.

```bash
git clone https://github.com/Santhosh-zeta/ColdGuard.git
cd ColdGuard
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
```

### CLI in 60 seconds

```bash
pip install -e .        # core engine only: NumPy, SciPy, pandas, python-dateutil
coldguard --input data/raw/demo_dpt_power_outage.csv --vaccine DPT --seed 42
```

Output (abridged):

```
ColdGuard Analysis â€” DPT (Diphtheria-Pertussis-Tetanus)
============================================================
âœ…  USE  â€” Vaccine retains sufficient potency. Safe to administer.

  Potency estimate : 99.8%
  90% CI           : 99.2% â€“ 100.0%
  Confidence       : 100%
  ...
  MKT: 11.55Â°C   Point estimate: 99.95%
```

More things to try (`python coldguard_cli.py` works the same as `coldguard`):

```bash
coldguard validate --input data/raw/logging_gap.csv                     # check a log without analysing it
coldguard -i data/raw/extended_excursion_25c.csv -v OPV -o report.json  # full JSON report to a file
coldguard -i data/raw/freeze_event.csv -v HepB --json                   # full JSON to stdout
coldguard -i my_log.csv -v MMR --tz UTC --samples 1000                  # naive timestamps in UTC, faster run
coldguard -i data/raw/demo_dpt_power_outage.csv -v DPT --fhir-output observation.json --immunization-reference Immunization/123
coldguard --help                                                        # all flags
```

A log is a CSV with a `timestamp` column (ISO 8601 or Unix seconds) and a temperature column (`temperature_celsius`, or any name containing `temp`). Comma, semicolon, tab and pipe delimiters and decimal commas are detected. Naive timestamps are read as `Asia/Kolkata` unless you pass `--tz`.

### Web app

```bash
pip install -e ".[web]"
streamlit run web_app/app.py
```

Pick a vaccine, upload a CSV or type readings in, and download the result as a PDF or JSON report. Step-by-step instructions for field staff are in the [user guide](docs/USER_GUIDE.md).

### REST API

```bash
pip install -e ".[api]"
uvicorn api.main:app --reload      # interactive docs at http://127.0.0.1:8000/docs
```

| Endpoint | Purpose |
|----------|---------|
| `POST /analyse` | Analyse one log (timestamps and temperatures as JSON) |
| `POST /batch-analyse` | Analyse up to 100 CSV logs in one request, with per-item errors |
| `POST /jobs`, `GET /jobs/{id}`, `DELETE /jobs/{id}` | Asynchronous batches of up to 5,000 logs |
| `POST /export/dhis2` | Analyse and return a DHIS2 `dataValues` payload |
| `POST /export/fhir` | Analyse and export a FHIR R4 Observation |
| `GET /vaccines`, `GET /vaccines/{key}`, `GET /health` | Metadata |

The API has **no authentication** and binds to `127.0.0.1` by default. Put an authenticating reverse proxy in front of it before exposing it. Full reference: [docs/API.md](docs/API.md).

### Docker

```bash
docker compose up api                                                    # API on 127.0.0.1:8000
docker compose run --rm cli -i data/raw/demo_dpt_power_outage.csv -v DPT --seed 42
```

### Mobile app (Android, offline)

The React Native / Expo app carries its own JavaScript port of the engine and works with no network. It needs Node.js (CI uses Node 22) and the Expo Go app on an Android phone.

```bash
cd mobile_app
npm ci
npx expo start      # scan the QR code with Expo Go; phone and computer on the same Wi-Fi
```

### Python

```python
from core.utils import parse_csv_log, run_analysis

timestamps, temperatures = parse_csv_log("data/raw/demo_dpt_power_outage.csv")
result = run_analysis("DPT", timestamps, temperatures, n_mc_samples=5000, seed=42)

dec = result["decision_output"]
print(dec.decision.value, round(dec.estimated_potency_pct, 1), dec.ci_90)
print(dec.natural_language_explanation)
```

## Screenshots

| Start | Result |
|-------|--------|
| <img src="docs/images/web-home.png" alt="ColdGuard home: upload a log or pick an example, with an empty result panel beside it" width="400"/> | <img src="docs/images/web-results.png" alt="ColdGuard result: INVESTIGATE verdict with a potency gauge, four key numbers, a 90% interval bar, temperature chart and next steps" width="400"/> |

## Features

- **Engine**: first-order Arrhenius integration, WHO Mean Kinetic Temperature, per-segment attribution of potency loss, a freeze-damage term for freeze-sensitive vaccines, vectorised Monte Carlo.
- **Honest output**: a 90% credible interval and P(potency â‰¥ threshold) behind every decision, data-quality warnings, and a SHA-256 audit hash.
- **Reproducible**: the seed is derived from the inputs by default and echoed in the result; pass `--seed` / `seed` to choose one.
- **Safe on bad input**: out-of-order or duplicate timestamps are rejected, API requests are size-limited, and long unmonitored gaps block an automatic USE.
- **Four interfaces**: CLI, Streamlit web app, FastAPI REST API (with async jobs and DHIS2 export), and an offline Android app.
- **12 vaccines** from India's UIP: DPT, OPV, MMR, BCG, HepB, IPV, Rotavirus, PCV, YF, JE, Typhoid, MenA.
- **7 languages** in the mobile app: English, Hindi, Tamil, Bengali, Telugu, Kannada and Odia, with key-parity tests.
- **Research tooling**: cold-chain scenario generator, protocol comparison (ColdGuard vs MKT vs VVM), calibration analysis, notebooks and a LaTeX paper draft.

<details>
<summary>Supported vaccines</summary>

| Code | Vaccine | Eâ‚ (kJ/mol) | Shelf life | Ref. temp | Min. potency | Freeze-sensitive |
|------|---------|:-----------:|:----------:|:---------:|:------------:|:----------------:|
| DPT | Diphtheria-Pertussis-Tetanus | 83 Â± 4 | 24 months | 5 Â°C | 80% | Yes |
| OPV | Oral Polio Vaccine | 112 Â± 6 | 6 months | 5 Â°C | 67% | No |
| MMR | Measles-Mumps-Rubella | 108 Â± 7 | 12 months | 5 Â°C | 80% | No |
| BCG | Bacillus Calmette-GuÃ©rin | 90 Â± 5 | 12 months | 5 Â°C | 80% | No |
| HepB | Hepatitis B | 70 Â± 4.5 | 24 months | 5 Â°C | 80% | Yes |
| IPV | Inactivated Polio Vaccine | 92 Â± 5.5 | 24 months | 5 Â°C | 80% | Yes |
| Rotavirus | Rotavirus Vaccine | 100 Â± 6 | 24 months | âˆ’15 Â°C | 80% | No |
| PCV | Pneumococcal Conjugate Vaccine | 77 Â± 4 | 24 months | 5 Â°C | 80% | Yes |
| YF | Yellow Fever Vaccine | 110 Â± 7 | 24 months | 5 Â°C | 80% | No |
| JE | Japanese Encephalitis Vaccine | 95 Â± 5.5 | 24 months | 5 Â°C | 80% | No |
| Typhoid | Typhoid (Vi Polysaccharide) Vaccine | 80 Â± 4.5 | 24 months | 5 Â°C | 80% | Yes |
| MenA | Meningitis A (MenA) Conjugate Vaccine | 85 Â± 5 | 24 months | 5 Â°C | 80% | Yes |

Eâ‚ values come from published ranges and have not yet been derived independently from primary stability data ([#20](https://github.com/Santhosh-zeta/ColdGuard/issues/20)). The Python, JSON and mobile parameter tables are kept identical by `tests/test_parameter_consistency.py`. See [docs/SCIENCE.md](docs/SCIENCE.md#7-vaccine-parameters) for sources.

</details>

<details>
<summary>Repository layout</summary>

```
core/             Scientific engine: arrhenius, bayesian, decision, vaccine_params, utils, export
api/              FastAPI service (main.py) and the in-memory async job queue (jobs.py)
web_app/          Streamlit app, components and PDF report
mobile_app/       React Native / Expo app with an offline JS engine and i18n files
coldguard_cli.py  Command-line runner (installed as `coldguard`)
simulation/       Cold-chain scenario generator and protocol comparison
validation/       Literature validation and calibration analysis
data/             raw/ scenario logs, validation/ (synthetic), parameters/ JSON
notebooks/        Exploration, parameter derivation, validation, simulation, paper figures
paper/            LaTeX draft and bibliography
docs/             SCIENCE, API, USER_GUIDE, adr/
tests/            pytest suite: engine, decision, API, CLI, parsing, i18n, golden scenarios
scripts/          check_no_hidden_code.py (supply-chain guard run in CI)
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for the design and its invariants.

</details>

## Project status and roadmap

ColdGuard is at **v0.2.1** (alpha). The engine, CLI, web app (also [hosted](https://coldguard-alpha.vercel.app)), API and mobile app work, and CI runs about 300 Python tests on Python 3.11 to 3.13 plus Jest tests for the mobile app. What the project does not yet have is evidence: real stability data, independently derived parameters and a field study.

The roadmap lives in the issue tracker. The main threads are:

| Theme | Issues |
|-------|--------|
| Scientific credibility | real validation data [#4](https://github.com/Santhosh-zeta/ColdGuard/issues/4), literature Eâ‚ [#20](https://github.com/Santhosh-zeta/ColdGuard/issues/20), posterior bias [#142](https://github.com/Santhosh-zeta/ColdGuard/issues/142), freeze dose-response [#78](https://github.com/Santhosh-zeta/ColdGuard/issues/78), calibrated cut-offs [#79](https://github.com/Santhosh-zeta/ColdGuard/issues/79), sensitivity analysis [#131](https://github.com/Santhosh-zeta/ColdGuard/issues/131) |
| Field data in | logger import adapters [#69](https://github.com/Santhosh-zeta/ColdGuard/issues/69), gap policy [#72](https://github.com/Santhosh-zeta/ColdGuard/issues/72), Fahrenheit detection [#58](https://github.com/Santhosh-zeta/ColdGuard/issues/58), multi-logger timelines [#135](https://github.com/Santhosh-zeta/ColdGuard/issues/135) |
| Results out | tamper-evident audit record [#71](https://github.com/Santhosh-zeta/ColdGuard/issues/71), FHIR export [#82](https://github.com/Santhosh-zeta/ColdGuard/issues/82), district dashboard [#75](https://github.com/Santhosh-zeta/ColdGuard/issues/75), share via WhatsApp / SMS [#90](https://github.com/Santhosh-zeta/ColdGuard/issues/90) |
| Reach | browser-only PWA [#74](https://github.com/Santhosh-zeta/ColdGuard/issues/74), accessibility [#89](https://github.com/Santhosh-zeta/ColdGuard/issues/89), more languages [#66](https://github.com/Santhosh-zeta/ColdGuard/issues/66), Hindi review [#65](https://github.com/Santhosh-zeta/ColdGuard/issues/65) |
| Engineering | Python/JS parity [#70](https://github.com/Santhosh-zeta/ColdGuard/issues/70), API auth and rate limits [#76](https://github.com/Santhosh-zeta/ColdGuard/issues/76), PyPI release [#98](https://github.com/Santhosh-zeta/ColdGuard/issues/98), production deployment [#133](https://github.com/Santhosh-zeta/ColdGuard/issues/133) |

Browse by label: [level 1](https://github.com/Santhosh-zeta/ColdGuard/labels/level%201) Â· [level 2](https://github.com/Santhosh-zeta/ColdGuard/labels/level%202) Â· [level 3](https://github.com/Santhosh-zeta/ColdGuard/labels/level%203) Â· [scientific](https://github.com/Santhosh-zeta/ColdGuard/labels/scientific) Â· [i18n](https://github.com/Santhosh-zeta/ColdGuard/labels/i18n) Â· [help wanted](https://github.com/Santhosh-zeta/ColdGuard/labels/help%20wanted). Release history is in [CHANGELOG.md](CHANGELOG.md).

## Contributing (WOCS 2026)

ColdGuard is a [Winter of Code Social](https://github.com/Santhosh-zeta/ColdGuard/labels/wocs) project, and first-time contributors are welcome. You do not need to be a developer: translators, health workers and scientists are just as useful.

| Label | Good for | Examples |
|-------|----------|----------|
| `level 1` | A first PR: docs, translations, small fixes and tests | FAQ page [#112](https://github.com/Santhosh-zeta/ColdGuard/issues/112), glossary [#92](https://github.com/Santhosh-zeta/ColdGuard/issues/92), runnable examples [#93](https://github.com/Santhosh-zeta/ColdGuard/issues/93), devcontainer [#67](https://github.com/Santhosh-zeta/ColdGuard/issues/67) |
| `level 2` | A feature or component across a few files | what-if simulator [#95](https://github.com/Santhosh-zeta/ColdGuard/issues/95), shelf-life estimate [#94](https://github.com/Santhosh-zeta/ColdGuard/issues/94), parser fuzzing [#130](https://github.com/Santhosh-zeta/ColdGuard/issues/130) |
| `level 3` | Architecture or research; agree a plan first | WebAssembly core [#134](https://github.com/Santhosh-zeta/ColdGuard/issues/134), signed releases [#136](https://github.com/Santhosh-zeta/ColdGuard/issues/136) |

1. Pick an **unassigned** issue at your level and comment `/assign` (or "I'd like to work on this"). The first person to ask is assigned. Hold one issue at a time.
2. For `level 3`, post a short plan or open a draft PR before writing most of the code.
3. Fork, branch from an up-to-date `main`, make the change with tests, and open a PR that says `Closes #<number>`.

The full path from fork to merged PR, including the exact checks CI runs, is in [CONTRIBUTING.md](CONTRIBUTING.md). Questions go to [Discussions](https://github.com/Santhosh-zeta/ColdGuard/discussions). Please follow the [Code of Conduct](CODE_OF_CONDUCT.md), and report security problems privately as described in [SECURITY.md](SECURITY.md).

<a href="https://github.com/Santhosh-zeta/ColdGuard/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=Santhosh-zeta/ColdGuard" alt="ColdGuard contributors" />
</a>

## Scientific references

| Source | Used for |
|--------|----------|
| WHO/GPV/98.07, Galazka A et al., *Thermostability of Vaccines*, 1998 | Eâ‚ values, stability data |
| WHO/IVB/06.10, *Temperature Sensitivity of Vaccines*, 2006 | MKT method, VVM specifications |
| ICH Q1E, *Evaluation of Stability Data*, 2003 | Arrhenius stability framework |
| Matthias DM et al., *Vaccine* 25(20), 2007 | Prevalence of freezing in the cold chain |

## Citation

If ColdGuard helps your work, please cite it. GitHub's **Cite this repository** button reads [CITATION.cff](CITATION.cff).

```bibtex
@software{coldguard,
  title   = {ColdGuard: Kinetic-Bayesian Vaccine Potency Estimation for India's Cold Chain},
  author  = {Santhosh V},
  year    = {2026},
  version = {0.2.1},
  url     = {https://github.com/Santhosh-zeta/ColdGuard},
  license = {MIT}
}
```

## Licence

[MIT](LICENSE). Free to use, modify and deploy, including in public health programmes. The research-prototype warning above still applies.
