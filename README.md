<div align="center">

# ColdGuard

**Estimate whether a vaccine is still potent after a cold-chain temperature excursion, and say how sure the estimate is.**

*Don't discard vaccines that are still potent. Don't administer ones that aren't.*

[![CI](https://github.com/Santhosh-zeta/ColdGuard/actions/workflows/test.yml/badge.svg)](https://github.com/Santhosh-zeta/ColdGuard/actions/workflows/test.yml)
[![Lint](https://github.com/Santhosh-zeta/ColdGuard/actions/workflows/lint.yml/badge.svg)](https://github.com/Santhosh-zeta/ColdGuard/actions/workflows/lint.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3b82f6.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-22c55e.svg)](LICENSE)
[![Good first issues](https://img.shields.io/github/issues/Santhosh-zeta/ColdGuard/good%20first%20issue?label=good%20first%20issues&color=7057ff)](https://github.com/Santhosh-zeta/ColdGuard/labels/good%20first%20issue)

[हिन्दी](README.hi.md) · [User guide](docs/USER_GUIDE.md) · [Science](docs/SCIENCE.md) · [API](docs/API.md) · [Architecture](ARCHITECTURE.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

**[Try it live → coldguard-alpha.vercel.app](https://coldguard-alpha.vercel.app)**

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
    A(["Temperature log<br/>CSV · JSON · manual entry"]) --> B["Validate input<br/>ordering · range · gaps · freeze events"]
    B --> C["Arrhenius integration<br/>k(T) = A·exp(−Ea / RT), trapezoidal rule"]
    C --> D["Monte Carlo<br/>sample Ea, A and sensor noise"]
    D --> E["Posterior<br/>mean · 90% interval · P(potency ≥ threshold)"]
    E --> F{"Decision"}
    F -->|"P > 0.90"| G(["USE"])
    F -->|"0.70 < P ≤ 0.90"| H(["INVESTIGATE"])
    F -->|"P ≤ 0.70"| I(["DISCARD"])
    E --> J["Explanation · segment attribution · SHA-256 audit hash"]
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
ColdGuard Analysis — DPT (Diphtheria-Pertussis-Tetanus)
============================================================
✅  USE  — Vaccine retains sufficient potency. Safe to administer.

  Potency estimate : 99.8%
  90% CI           : 99.2% – 100.0%
  Confidence       : 100%
  ...
  MKT: 11.55°C   Point estimate: 99.95%
```

More things to try (`python coldguard_cli.py` works the same as `coldguard`):

```bash
coldguard validate --input data/raw/logging_gap.csv                     # check a log without analysing it
coldguard -i data/raw/extended_excursion_25c.csv -v OPV -o report.json  # full JSON report to a file
coldguard -i data/raw/freeze_event.csv -v HepB --json                   # full JSON to stdout
coldguard -i my_log.csv -v MMR --tz UTC --samples 1000                  # naive timestamps in UTC, faster run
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
- **Honest output**: a 90% credible interval and P(potency ≥ threshold) behind every decision, data-quality warnings, and a SHA-256 audit hash.
- **Reproducible**: the seed is derived from the inputs by default and echoed in the result; pass `--seed` / `seed` to choose one.
- **Safe on bad input**: out-of-order or duplicate timestamps are rejected, API requests are size-limited, and long unmonitored gaps block an automatic USE.
- **Four interfaces**: CLI, Streamlit web app, FastAPI REST API (with async jobs and DHIS2 export), and an offline Android app.
- **12 vaccines** from India's UIP: DPT, OPV, MMR, BCG, HepB, IPV, Rotavirus, PCV, YF, JE, Typhoid, MenA.
- **7 languages** in the mobile app: English, Hindi, Tamil, Bengali, Telugu, Kannada and Odia, with key-parity tests.
- **Research tooling**: cold-chain scenario generator, protocol comparison (ColdGuard vs MKT vs VVM), calibration analysis, notebooks and a LaTeX paper draft.

<details>
<summary>Supported vaccines</summary>

| Code | Vaccine | Eₐ (kJ/mol) | Shelf life | Ref. temp | Min. potency | Freeze-sensitive |
|------|---------|:-----------:|:----------:|:---------:|:------------:|:----------------:|
| DPT | Diphtheria-Pertussis-Tetanus | 83 ± 4 | 24 months | 5 °C | 80% | Yes |
| OPV | Oral Polio Vaccine | 112 ± 6 | 6 months | 5 °C | 67% | No |
| MMR | Measles-Mumps-Rubella | 108 ± 7 | 12 months | 5 °C | 80% | No |
| BCG | Bacillus Calmette-Guérin | 90 ± 5 | 12 months | 5 °C | 80% | No |
| HepB | Hepatitis B | 70 ± 4.5 | 24 months | 5 °C | 80% | Yes |
| IPV | Inactivated Polio Vaccine | 92 ± 5.5 | 24 months | 5 °C | 80% | Yes |
| Rotavirus | Rotavirus Vaccine | 100 ± 6 | 24 months | −15 °C | 80% | No |
| PCV | Pneumococcal Conjugate Vaccine | 77 ± 4 | 24 months | 5 °C | 80% | Yes |
| YF | Yellow Fever Vaccine | 110 ± 7 | 24 months | 5 °C | 80% | No |
| JE | Japanese Encephalitis Vaccine | 95 ± 5.5 | 24 months | 5 °C | 80% | No |
| Typhoid | Typhoid (Vi Polysaccharide) Vaccine | 80 ± 4.5 | 24 months | 5 °C | 80% | Yes |
| MenA | Meningitis A (MenA) Conjugate Vaccine | 85 ± 5 | 24 months | 5 °C | 80% | Yes |

Eₐ values come from published ranges and have not yet been derived independently from primary stability data ([#20](https://github.com/Santhosh-zeta/ColdGuard/issues/20)). The Python, JSON and mobile parameter tables are kept identical by `tests/test_parameter_consistency.py`. See [docs/SCIENCE.md](docs/SCIENCE.md#7-vaccine-parameters) for sources.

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
| Scientific credibility | real validation data [#4](https://github.com/Santhosh-zeta/ColdGuard/issues/4), literature Eₐ [#20](https://github.com/Santhosh-zeta/ColdGuard/issues/20), posterior bias [#142](https://github.com/Santhosh-zeta/ColdGuard/issues/142), freeze dose-response [#78](https://github.com/Santhosh-zeta/ColdGuard/issues/78), calibrated cut-offs [#79](https://github.com/Santhosh-zeta/ColdGuard/issues/79), sensitivity analysis [#131](https://github.com/Santhosh-zeta/ColdGuard/issues/131) |
| Field data in | logger import adapters [#69](https://github.com/Santhosh-zeta/ColdGuard/issues/69), gap policy [#72](https://github.com/Santhosh-zeta/ColdGuard/issues/72), Fahrenheit detection [#58](https://github.com/Santhosh-zeta/ColdGuard/issues/58), multi-logger timelines [#135](https://github.com/Santhosh-zeta/ColdGuard/issues/135) |
| Results out | tamper-evident audit record [#71](https://github.com/Santhosh-zeta/ColdGuard/issues/71), FHIR export [#82](https://github.com/Santhosh-zeta/ColdGuard/issues/82), district dashboard [#75](https://github.com/Santhosh-zeta/ColdGuard/issues/75), share via WhatsApp / SMS [#90](https://github.com/Santhosh-zeta/ColdGuard/issues/90) |
| Reach | browser-only PWA [#74](https://github.com/Santhosh-zeta/ColdGuard/issues/74), accessibility [#89](https://github.com/Santhosh-zeta/ColdGuard/issues/89), more languages [#66](https://github.com/Santhosh-zeta/ColdGuard/issues/66), Hindi review [#65](https://github.com/Santhosh-zeta/ColdGuard/issues/65) |
| Engineering | Python/JS parity [#70](https://github.com/Santhosh-zeta/ColdGuard/issues/70), API auth and rate limits [#76](https://github.com/Santhosh-zeta/ColdGuard/issues/76), PyPI release [#98](https://github.com/Santhosh-zeta/ColdGuard/issues/98), production deployment [#133](https://github.com/Santhosh-zeta/ColdGuard/issues/133) |

Browse by label: [level 1](https://github.com/Santhosh-zeta/ColdGuard/labels/level%201) · [level 2](https://github.com/Santhosh-zeta/ColdGuard/labels/level%202) · [level 3](https://github.com/Santhosh-zeta/ColdGuard/labels/level%203) · [scientific](https://github.com/Santhosh-zeta/ColdGuard/labels/scientific) · [i18n](https://github.com/Santhosh-zeta/ColdGuard/labels/i18n) · [help wanted](https://github.com/Santhosh-zeta/ColdGuard/labels/help%20wanted). Release history is in [CHANGELOG.md](CHANGELOG.md).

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

## Contributors

Thanks to everyone who contributes to ColdGuard. [Contribution key](https://allcontributors.org/docs/en/emoji-key)

<!-- ALL-CONTRIBUTORS-LIST:START - Do not remove or modify this section -->
<!-- prettier-ignore-start -->
<!-- markdownlint-disable -->
<table>
  <tbody>
    <tr>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/anavshukla2004"><img src="https://avatars.githubusercontent.com/u/160575822?v=4&size=64" width="64px" height="64px" alt="anavshukla2004"/><br /><sub><b>anavshukla2004</b></sub></a><br /><a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=anavshukla2004" title="Code">💻</a></td>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/Santhosh-zeta/ColdGuard/commit/0fffefa964a8293f43a3773111b7e6db5e5203bb"><img src="https://avatars.githubusercontent.com/u/101915083?v=4&size=64" width="64px" height="64px" alt="bfs2021"/><br /><sub><b>bfs2021</b></sub></a><br /><a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=bfs2021" title="Code">💻</a> <a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=bfs2021" title="Tests">⚠️</a></td>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/Chirudeva-Reddy"><img src="https://avatars.githubusercontent.com/u/189002530?v=4&size=64" width="64px" height="64px" alt="Chirudeva-Reddy"/><br /><sub><b>Chirudeva-Reddy</b></sub></a><br /><a href="#translation-Chirudeva-Reddy" title="Translation">🌍</a> <a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=Chirudeva-Reddy" title="Code">💻</a></td>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/dropwinggroups"><img src="https://avatars.githubusercontent.com/u/265299793?v=4&size=64" width="64px" height="64px" alt="dropwinggroups"/><br /><sub><b>dropwinggroups</b></sub></a><br /><a href="https://github.com/Santhosh-zeta/ColdGuard/pulls?q=is%3Apr+reviewed-by%3Adropwinggroups" title="Reviewed Pull Requests">👀</a></td>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/gndakota"><img src="https://avatars.githubusercontent.com/u/23479105?v=4&size=64" width="64px" height="64px" alt="gndakota"/><br /><sub><b>gndakota</b></sub></a><br /><a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=gndakota" title="Code">💻</a></td>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/jdotc1"><img src="https://avatars.githubusercontent.com/u/138259519?v=4&size=64" width="64px" height="64px" alt="jdotc1"/><br /><sub><b>jdotc1</b></sub></a><br /><a href="#infra-jdotc1" title="Infrastructure (Hosting, Build-Tools, etc)">🚇</a></td>
    </tr>
    <tr>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/jeelthacker1"><img src="https://avatars.githubusercontent.com/u/61545145?v=4&size=64" width="64px" height="64px" alt="jeelthacker1"/><br /><sub><b>jeelthacker1</b></sub></a><br /><a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=jeelthacker1" title="Documentation">📖</a></td>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/koliashwin"><img src="https://avatars.githubusercontent.com/u/63775329?v=4&size=64" width="64px" height="64px" alt="koliashwin"/><br /><sub><b>koliashwin</b></sub></a><br /><a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=koliashwin" title="Code">💻</a></td>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/ktwu1997"><img src="https://avatars.githubusercontent.com/u/136313490?v=4&size=64" width="64px" height="64px" alt="ktwu1997"/><br /><sub><b>ktwu1997</b></sub></a><br /><a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=ktwu1997" title="Code">💻</a></td>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/lahari2506"><img src="https://avatars.githubusercontent.com/u/237686047?v=4&size=64" width="64px" height="64px" alt="lahari2506"/><br /><sub><b>lahari2506</b></sub></a><br /><a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=lahari2506" title="Code">💻</a> <a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=lahari2506" title="Tests">⚠️</a></td>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/MM071022"><img src="https://avatars.githubusercontent.com/u/289144926?v=4&size=64" width="64px" height="64px" alt="MM071022"/><br /><sub><b>MM071022</b></sub></a><br /><a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=MM071022" title="Code">💻</a></td>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/Mr45401"><img src="https://avatars.githubusercontent.com/u/185895283?v=4&size=64" width="64px" height="64px" alt="Mr45401"/><br /><sub><b>Mr45401</b></sub></a><br /><a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=Mr45401" title="Code">💻</a></td>
    </tr>
    <tr>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/Nandaninaulaa"><img src="https://avatars.githubusercontent.com/u/159722679?v=4&size=64" width="64px" height="64px" alt="Nandaninaulaa"/><br /><sub><b>Nandaninaulaa</b></sub></a><br /><a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=Nandaninaulaa" title="Code">💻</a></td>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/nanjundachitra100-del"><img src="https://avatars.githubusercontent.com/u/249452412?v=4&size=64" width="64px" height="64px" alt="nanjundachitra100-del"/><br /><sub><b>nanjundachitra100-del</b></sub></a><br /><a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=nanjundachitra100-del" title="Code">💻</a> <a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=nanjundachitra100-del" title="Documentation">📖</a> <a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=nanjundachitra100-del" title="Tests">⚠️</a></td>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/NansKong"><img src="https://avatars.githubusercontent.com/u/142072744?v=4&size=64" width="64px" height="64px" alt="NansKong"/><br /><sub><b>NansKong</b></sub></a><br /><a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=NansKong" title="Code">💻</a></td>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/palashkuchroo"><img src="https://avatars.githubusercontent.com/u/41935904?v=4&size=64" width="64px" height="64px" alt="palashkuchroo"/><br /><sub><b>palashkuchroo</b></sub></a><br /><a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=palashkuchroo" title="Tests">⚠️</a></td>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/Phantom6Paradise7"><img src="https://avatars.githubusercontent.com/u/246823359?v=4&size=64" width="64px" height="64px" alt="Phantom6Paradise7"/><br /><sub><b>Phantom6Paradise7</b></sub></a><br /><a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=Phantom6Paradise7" title="Code">💻</a></td>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/pkray2012"><img src="https://avatars.githubusercontent.com/u/262010918?v=4&size=64" width="64px" height="64px" alt="pkray2012"/><br /><sub><b>pkray2012</b></sub></a><br /><a href="#translation-pkray2012" title="Translation">🌍</a> <a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=pkray2012" title="Tests">⚠️</a></td>
    </tr>
    <tr>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/Santhosh-zeta"><img src="https://avatars.githubusercontent.com/u/222962727?v=4&size=64" width="64px" height="64px" alt="Santhosh-zeta"/><br /><sub><b>Santhosh-zeta</b></sub></a><br /><a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=Santhosh-zeta" title="Code">💻</a> <a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=Santhosh-zeta" title="Documentation">📖</a> <a href="#translation-Santhosh-zeta" title="Translation">🌍</a> <a href="https://github.com/Santhosh-zeta/ColdGuard/pulls?q=is%3Apr+reviewed-by%3ASanthosh-zeta" title="Reviewed Pull Requests">👀</a> <a href="#maintenance-Santhosh-zeta" title="Maintenance">🚧</a></td>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/sanyagilhotra"><img src="https://avatars.githubusercontent.com/u/94508569?v=4&size=64" width="64px" height="64px" alt="sanyagilhotra"/><br /><sub><b>sanyagilhotra</b></sub></a><br /><a href="#translation-sanyagilhotra" title="Translation">🌍</a> <a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=sanyagilhotra" title="Documentation">📖</a></td>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/sonuraj-dev"><img src="https://avatars.githubusercontent.com/u/186015891?v=4&size=64" width="64px" height="64px" alt="sonuraj-dev"/><br /><sub><b>sonuraj-dev</b></sub></a><br /><a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=sonuraj-dev" title="Code">💻</a></td>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/SynthReaper"><img src="https://avatars.githubusercontent.com/u/197953498?v=4&size=64" width="64px" height="64px" alt="SynthReaper"/><br /><sub><b>SynthReaper</b></sub></a><br /><a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=SynthReaper" title="Code">💻</a></td>
      <td align="center" valign="top" width="16.66%"><a href="https://github.com/YASWANTH1976"><img src="https://avatars.githubusercontent.com/u/140506928?v=4&size=64" width="64px" height="64px" alt="YASWANTH1976"/><br /><sub><b>YASWANTH1976</b></sub></a><br /><a href="https://github.com/Santhosh-zeta/ColdGuard/commits?author=YASWANTH1976" title="Documentation">📖</a></td>
    </tr>
  </tbody>
</table>

<!-- markdownlint-restore -->
<!-- prettier-ignore-end -->

<!-- ALL-CONTRIBUTORS-LIST:END -->

## Scientific references

| Source | Used for |
|--------|----------|
| WHO/GPV/98.07, Galazka A et al., *Thermostability of Vaccines*, 1998 | Eₐ values, stability data |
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
