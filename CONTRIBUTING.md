# Contributing to ColdGuard

Thank you for your interest in contributing! ColdGuard is a public health project — every contribution directly impacts vaccine wastage reduction and immunisation effectiveness in India and beyond.

---

## Table of Contents

- [Who Should Contribute](#who-should-contribute)
- [Ways to Contribute](#ways-to-contribute)
- [Development Setup](#development-setup)
- [Project Structure](#project-structure)
- [Scientific Contributions](#scientific-contributions)
- [Code Standards](#code-standards)
- [Submitting a Pull Request](#submitting-a-pull-request)
- [Adding a New Vaccine](#adding-a-new-vaccine)
- [Reporting Bugs](#reporting-bugs)
- [Community](#community)

---

## Who Should Contribute

We welcome contributions from:

- **Software engineers** — Python, React Native, data pipelines
- **Pharmaceutical scientists / pharmacokineticists** — Arrhenius parameters, stability data validation
- **Public health professionals** — Field usability, Hindi/regional language review, protocol alignment with WHO guidelines
- **Data scientists** — Monte Carlo methods, Bayesian inference, uncertainty quantification
- **UX designers** — Mobile UI, accessibility for low-literacy users
- **Anyone** who has ever dealt with a cold chain temperature alarm and wanted a better answer

---

## Ways to Contribute

| Type | Where |
|------|--------|
| 🐛 Bug reports | [Open an issue](https://github.com/Santhosh-zeta/ColdGuard/issues/new?template=bug_report.md) |
| 💡 Feature ideas | [Open an issue](https://github.com/Santhosh-zeta/ColdGuard/issues/new?template=feature_request.md) |
| 🧬 New vaccine parameters | [Open an issue](https://github.com/Santhosh-zeta/ColdGuard/issues/new?template=vaccine_addition.md) |
| 📖 Docs improvements | Edit any file in `docs/` and open a PR |
| 🌐 Translations | Edit `mobile_app/src/i18n/` — Hindi, Tamil, Telugu, Kannada, Bengali, etc. |
| Logger export samples | Use the [logger format form](https://github.com/Santhosh-zeta/ColdGuard/issues/new?template=logger_format.yml) to share an anonymised sample for the [logger adapter work](https://github.com/Santhosh-zeta/ColdGuard/issues/69) |
| 📊 Validation data | Add published stability data to `data/validation/` |
| 🔬 Scientific review | Review Arrhenius parameters in `core/vaccine_params.py` against primary literature |
| 💻 Code | See open issues labelled `good first issue` |

---

## Good First Issues

New to the project? Start with the issues labelled
[`good first issue`](https://github.com/Santhosh-zeta/ColdGuard/labels/good%20first%20issue).

- Browse the label, pick an unassigned issue, and comment to say you are working on it
- Not sure where to start? Translation fixes (`mobile_app/src/i18n/`) and docs improvements (`docs/`) are good entry points
- If you want to propose a translation, use the [translation request template](https://github.com/Santhosh-zeta/ColdGuard/issues/new?template=translation_request.md)

---

## Development Setup

### Quick start in 5 minutes

The development container provides Python 3.11, Node.js 22 and GNU Make.
The first build and dependency downloads can take longer than five minutes,
depending on your connection and machine.

**GitHub Codespaces:** Open your fork on GitHub, choose **Code → Codespaces →
Create codespace** on your working branch. The container builds and installs
Python and mobile dependencies automatically. Once setup finishes, open a
terminal and run `make test`, `make lint` and `make mobile-test`.
Codespaces usage may count against your account's included quota.

**VS Code locally:** Install Docker and the Dev Containers extension, open
your checkout, then choose **Dev Containers: Reopen in Container** from the
Command Palette. The same configuration installs dependencies into the
workspace's `.venv` and `mobile_app/node_modules`.

**Without a container (Linux, macOS or WSL):** Install Python 3.11+, Node.js 22,
GNU Make and Git. From the checkout root:

```bash
python -m venv .venv
make install
make test
make lint
make mobile-test
```

| Command | Purpose |
| --- | --- |
| `make install` | Install the editable Python package with web, API and dev extras, and install mobile dependencies with npm ci |
| `make test` | Run the Python correctness suite |
| `make lint` | Run the same Ruff checks as CI |
| `make api` | Start the API on port 8000 |
| `make web` | Start the Streamlit app on port 8501 |
| `make mobile-test` | Run mobile Jest tests in CI mode |

Run the API and web targets in separate terminals. In a Codespace or dev
container, open the forwarded port from VS Code's Ports panel. Locally,
visit `http://127.0.0.1:8000/docs` or `http://127.0.0.1:8501`.

Make uses `.venv/bin/python` when present; otherwise it uses `python` from the
current PATH. Override with `make test PYTHON=/path/to/python` if needed.
The editable installation lets imports work without setting PYTHONPATH.

These servers are local development services, not production deployments.
They bind to loopback by default. Keep forwarded Codespaces ports private
unless you have deliberately secured the application.

On native Windows without Make, activate a virtual environment and use the
direct Python/npm commands below rather than these Make targets.

### Prerequisites

- Python 3.11+
- Node.js 22 and npm (matches mobile CI)
- Git

### Clone and install

```bash
git clone https://github.com/Santhosh-zeta/ColdGuard.git
cd ColdGuard

# Python engine, web app, API, and test dependencies
pip install -e ".[web,api,dev]"

# Run tests to verify setup
python -m pytest tests/ -v
```

### Mobile app setup

```bash
cd mobile_app
npm ci
npx expo start          # opens Expo Go on your device
```

### Quick smoke test

```bash
python coldguard_cli.py \
    --input data/raw/demo_dpt_power_outage.csv \
    --vaccine DPT
```

---

## Project Structure

```
core/               ← Scientific engine. Most impactful contributions live here.
├── arrhenius.py    ← Arrhenius integrator, MKT, segment attribution
├── bayesian.py     ← Monte Carlo uncertainty propagation
├── decision.py     ← USE/INVESTIGATE/DISCARD logic
└── vaccine_params.py ← VaccineParams dataclass + VACCINE_DB

tests/              ← pytest suite. Every PR must keep 107/107 green.
data/raw/           ← Temperature log CSVs for testing and demo
mobile_app/src/     ← React Native app + offline JS engine
web_app/            ← Streamlit web application
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for detailed design decisions and invariants.

---

## Scientific Contributions

ColdGuard's correctness depends on accurate kinetic parameters. If you have access to primary pharmaceutical stability literature:

1. **Verification** — Check that our Eₐ values match published ranges (see `docs/SCIENCE.md`).
2. **Real validation data** — Add published temperature-potency pairs to `data/validation/` as CSV with columns `temperature_celsius,time_hours,potency_fraction,source_doi`.
3. **New vaccines** — See [Adding a New Vaccine](#adding-a-new-vaccine).
4. **Freeze damage model** — A freeze accumulation model for DPT/HepB/IPV/PCV would be a major contribution.

All scientific changes must cite a primary source (WHO document, peer-reviewed paper, or manufacturer package insert) in the PR description.

---

## Code Standards

### Python

- Format: **black** (`pip install black && black .`)
- Lint: **ruff** (`pip install ruff && ruff check .`)
- Type hints on all public functions
- No comments explaining *what* the code does — only *why* (hidden constraints, Arrhenius invariants, etc.)
- Temperature must always be in **Kelvin** inside `core/` — convert at the boundary, never mid-function

### JavaScript (mobile engine)

- The JS engine in `mobile_app/src/engine/arrhenius.js` must mirror the Python core exactly
- Any change to the Python decision logic must be reflected in the JS port
- Test by running the same scenario through both engines and comparing outputs

### Tests

- Every new feature needs a test
- Every bug fix needs a regression test
- The test suite must stay at **107/107 passing** (or more if you add tests)
- Run: `PYTHONPATH=. python -m pytest tests/ -v`

### Commit messages

Use the conventional commits style:

```
feat(bayesian): add PyMC MCMC posterior as alternative sampler
fix(arrhenius): correct temperature conversion for Rotavirus ref temp
docs(api): document potency_samples return key
test(scenarios): add BCG extended excursion scenario
data(validation): add HepB stability points from WHO/GPV/98.07
```

---

## Submitting a Pull Request

1. **Fork** the repo and create a branch: `git checkout -b feat/your-feature`
2. Make your changes with tests
3. Run the full test suite: `PYTHONPATH=. python -m pytest tests/ -v`
4. Open a PR against `main`
5. Fill in the PR template — especially the scientific justification for any parameter changes
6. A maintainer will review within 7 days

### PR checklist

- [ ] Tests pass (`107+/107`)
- [ ] New code has corresponding tests
- [ ] Scientific changes cite a primary source
- [ ] Mobile JS engine updated if Python core changed
- [ ] `docs/` updated if public API changed
- [ ] No Claude/AI attribution in commit messages — your name only

---

## Adding a New Vaccine

To add a vaccine not currently in `VACCINE_DB`:

1. Open an issue using the [Vaccine Addition template](https://github.com/Santhosh-zeta/ColdGuard/issues/new?template=vaccine_addition.md) with the primary source citation
2. Add the `VaccineParams` entry to `core/vaccine_params.py` — derive A from shelf-life using `derive_A_from_shelf_life()`
3. Add the matching entry to `mobile_app/src/engine/arrhenius.js` `VACCINE_DB`
4. Add at least one scenario CSV to `data/raw/`
5. Add at least one test in `tests/test_scenarios.py`
6. Document the parameter source in the PR

See [ARCHITECTURE.md — Adding a new vaccine](ARCHITECTURE.md) for the exact steps.

---

## Reporting Bugs

Use the [bug report template](https://github.com/Santhosh-zeta/ColdGuard/issues/new?template=bug_report.md). Include:

- Your OS, Python version
- The exact command / input that triggered the bug
- The temperature CSV if the bug is scenario-specific (anonymise if needed)
- Expected vs actual output

For **scientific bugs** (wrong potency calculation, wrong decision), this is critical — please include the temperature log and cite what the correct result should be.

---

## Community

- Be welcoming and respectful — see [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- This is a public health project. We prioritise contributions that directly improve field usability for ANMs and cold chain officers in low-resource settings.
- Questions? Open a [GitHub Discussion](https://github.com/Santhosh-zeta/ColdGuard/discussions) or an issue.

---

## Recognition

All contributors are credited in [CHANGELOG.md](CHANGELOG.md). Scientific contributors (those who add or verify kinetic parameters) will be acknowledged in the research paper acknowledgements section.

---

## AI Usage Policy

AI-assisted contributions are welcome in ColdGuard, provided the contributor stays fully responsible for the work:

- **Understand and test what you submit.** Run the code and the test suite yourself before opening a pull request. You should be able to explain every change you make.
- **Disclose meaningful AI assistance** in the pull request description (which tool, and what it helped with).
- **Verify scientific content against primary sources.** Arrhenius parameters, stability data, thresholds and citations must never be taken from an AI tool without checking the original literature, because errors here can affect real vaccine decisions.
- **No unreviewed bulk or auto-generated pull requests.** Low-effort, mass-produced or unexplained submissions will be closed.
- Maintainers may ask you to walk through your changes; pull requests that the author cannot explain may be declined.

These rules apply to everyone, including Winter of Code Social participants. Contributors who knowingly break them may have their contribution declined and may be reported to the programme organisers.
