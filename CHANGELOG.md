# Changelog

All notable changes to ColdGuard are documented here. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versioning follows [Semantic Versioning](https://semver.org/).

---

## [Unreleased]

### Added
- Tamper-evident audit record v2 (`AUDIT_SCHEMA_VERSION = 2`, `build_audit_record`, `compute_audit_hash`) binding engine version, vaccine key + parameter digest, little-endian float64 input array digests, `n_mc_samples`, `seed`, `logger_accuracy_C`, `initial_potency`, decision, and rounded posterior summary (#71).
- `coldguard verify report.json [--input log.csv]` CLI subcommand to check the canonical v2 audit hash and optionally re-run the analysis to detect input/parameter tampering.
- API `DecisionOutput` now returns `audit_record` alongside `audit_hash`.

## [0.2.1] - 2026-12-22

### Added
- `core.utils.parse_csv_text()` parses CSV that is already in memory. The API's `/batch-analyse` and the hosted web app use it, so CSV text received over the network can never be treated as a file path (CodeQL `py/path-injection`).
- Hosted web app for Vercel (`vercel_app.py`, `site/`), live at https://coldguard-alpha.vercel.app: a light, two-panel page where you upload a log or tap an example, and get a verdict card with a potency gauge, the chance of meeting the minimum, MKT, a 90% interval bar, a temperature chart, next steps and the reasoning, with bounded requests and optional sign-in to keep a history of analysis summaries in Supabase. See `docs/DEPLOY.md`.
- Optional database: a `coldguard` schema for a shared Supabase project (`supabase/migrations/`), with `profiles` and `analyses` tables, row level security on both, lazy profile creation and no patient or facility fields; documented in `docs/DATABASE.md` with `.env.example`. The apps still work fully offline; history sync (#73) and the district dashboard (#75) can build on it.
- Type hints for the core analysis API and mypy type checking in CI.
- Tests: added Hypothesis property-based checks for physical monotonicity across Arrhenius rate, degradation, potency, Mean Kinetic Temperature (MKT), seeded Monte Carlo potency distributions, and freeze-damage retention (#68).
- Odia (ଓଡ଼ିଆ) translation of the mobile app (`or`), added to the language toggle and the i18n tests (#66)
- Web app redesign: a guided three-step flow (temperature log, vaccine, result) with a design system and theme (`.streamlit/config.toml`), sample logs from `data/raw/` in one click, typed readings in an editable table, a decision card with icon and word (WCAG AA colours), metric tiles (potency, 90% interval, chance above the minimum, MKT, time above 8 °C / below 2 °C), tabs for the restyled charts, segment table, data quality and next steps, and PDF / JSON / segments CSV downloads. CSV upload now uses `core.utils.parse_csv_log` with a logger time-zone choice, and a bad file gets a plain-language message with the row number instead of a traceback.
- PDF report: decision banner, key figures, temperature chart, next steps, analysis details and a disclaimer footer.
- Mobile: a small design system in `mobile_app/src/theme/` (colour roles, spacing, radii, typography, 48dp touch target, decision colours) with a test that checks every colour pair against WCAG 2.1 AA; palettes are structured so a dark palette can be added later

### Changed
- Mobile: refreshed UI. The input screen is three numbered steps (logger, vaccine, temperature log) with inline validation errors; the processing screen has a proper loading card and an in-screen error state with "Back to readings"; results use cards, a decision banner that always pairs colour with an icon and the word, a full-width potency bar with the 90% interval and threshold, and an SVG temperature chart that marks the >8 °C excursion zone. Previously hard-coded English texts (logger ID, QR scan and import messages, chart legends) are now translated in all 7 languages.

### Fixed
- Mobile: the JS engine now computes the probability against the vaccine's own minimum potency threshold (e.g. 67% for OPV) instead of the 0.80/0.67 buckets, and posterior percentiles and median use NumPy-style linear interpolation, matching `core/bayesian.py` (#61)
- CSV import: a column named `temperature_celsius` is now always used for the readings; before, an earlier column whose name merely contained "temp" (for example `temp_alarm` or `attempt`) was silently analysed instead
- CSV import: naive timestamps that cross a daylight-saving fall-back (the repeated hour, e.g. with `--tz Europe/London`) are no longer rejected as duplicates; the second occurrence is read as the later instant
- `parse_json_log` now reads naive ISO-8601 timestamps in an explicit IANA timezone (new `tz=` argument, default `Asia/Kolkata`, as for CSV) instead of the host machine's local time
- A timezone name too long for the filesystem now gives the usual "Unknown timezone" error (HTTP 422 on `/batch-analyse`) instead of an HTTP 500 / `OSError` that exposed the server's tzdata path
- `run_analysis` rejects `n_mc_samples` below 2 (0 used to crash with `IndexError`, 1 gave a NaN spread), an `initial_potency` outside 0 to 1 (values above 1 were silently clipped to 100% in the posterior) and a negative or non-finite `logger_accuracy_C` (NaN gave a NaN potency) with a clear `ValueError`. NumPy scalar settings no longer change the input-derived seed; integer settings such as `initial_potency=1` now derive the same seed as `1.0`, so their unseeded results differ from 0.2.0
- CLI: an `--output` path that cannot be written (missing folder, read-only location) is reported in one line with exit code 1 instead of a traceback, and `--samples` below 2 gives a clear error
- API: unexpected errors in `/analyse`, `/batch-analyse` and `/export/dhis2` are logged with the exception type only, so exception text that may contain temperature-log or facility data no longer reaches server logs
- API: `vaccine` and `tz` are limited to 64 characters and DHIS2 `org_unit` to 200, like `label`; these fields are echoed in responses and had no limit
- API jobs: the TTL now counts from a job's last activity, so a job that runs longer than `COLDGUARD_JOB_TTL_SECONDS` is no longer purged mid-run (its results were lost and polling returned 404); `expires_at` moves forward as the job progresses and finishes
- API jobs: if a worker process dies, the broken worker pool is replaced instead of failing every later job until the server restarts; only the items that were in flight are reported as errors

---

## [0.2.0] - 2026-12-10

**Security release. Everyone should update to this version and re-clone or rebase (see [UPGRADING.md](UPGRADING.md)).**

### Added
- API: `GET /vaccines/{key}` returns the full kinetic parameters for one vaccine (#60)
- CLI: `--validate-only` mode (and `validate` subcommand) to check a temperature log CSV and report data-quality findings (readings count, time span, sampling interval, min/max temperature, logging gaps, freeze readings, non-increasing timestamps, NaN values) in human-readable or `--json` format without running the analysis (#106)
- Mobile: scanning a logger QR code can now import the whole temperature log (timestamps + temperatures) into the input table, with validation and clear errors for unrecognised or invalid payloads; new tested parser `mobile_app/src/engine/qrPayload.js` (#19)
- CLI: `--version` and `--no-color` flags; ANSI colours are automatically disabled when `stdout` is not a TTY or `NO_COLOR` is set, and `stdout` is reconfigured to UTF-8 when supported
- `seed` option on `run_analysis`, the CLI (`--seed`) and the API for reproducible results; the seed is echoed in responses
- `POST /batch-analyse` (many CSV logs per request) and `POST /export/dhis2`; `core/export.py` (`to_dhis2_payload`)
- Dockerfile, docker-compose.yml, `.dockerignore`
- Complete Tamil and Bengali translations; automated i18n key-parity test
- `CITATION.cff`, `.editorconfig`, translation issue template, REST API docs

### Fixed
- Security: removed a malicious install-time loader (`mobile_app/init` and an injected `babel.config.js`) that downloaded and ran remote code on `npm start` / Babel load. Anyone who ran `npm start`, `npm test` or Metro in `mobile_app` since about 2026-11-11 should treat that machine as exposed and rotate credentials. Added `scripts/check_no_hidden_code.py` and a CI job to catch this pattern.
- API: request size limits (readings, CSV size, label length); internal errors no longer echo exception text; cancelling a job before it starts no longer leaks a job slot; job workers no longer receive the whole batch; the API now binds to 127.0.0.1 by default (`COLDGUARD_HOST` to change) and Docker Compose publishes on loopback only
- Monte Carlo logger noise is generated per chunk, so memory no longer scales with `n_samples x readings`
- Results are reproducible by default: when no seed is given one is derived from the inputs (the seed is echoed). Audit hash now also covers the vaccine and decision
- A log with an unmonitored gap over 24 h can no longer get an automatic `USE` (it becomes `INVESTIGATE`)
- CSV import: duplicate timestamp/temperature columns no longer crash; epoch-millisecond timestamps are detected; batch items outside -30..60 degC are rejected as on `/analyse`
- DHIS2 `period` must be a real ASCII `YYYYMMDD` date
- PDF report: text is escaped (a `<` no longer aborts report generation), a missing `ci_90` is handled, and the Unicode minus no longer renders as a black square
- Mobile: manual entry validates temperature range, increasing timestamps and numeric input; the Results screen shows the probability against the vaccine's own threshold (67% for OPV); processing errors are shown instead of silently navigating back
- Validation CSVs are now explicitly labelled `SYNTHETIC` (model output plus noise, not assay data) and regenerated from the current parameters; the parameters JSON now includes all 12 vaccines, with tests keeping Python, JSON and mobile tables in sync
- CSV naive timestamps (without an explicit UTC offset) are now interpreted in an explicit IANA timezone (defaulting to `Asia/Kolkata` instead of the host machine's local timezone), configurable via `parse_csv_log(..., tz=...)`, the CLI `--tz` flag, and the `tz` field on `POST /batch-analyse` (#59)
- CSV import now auto-detects the delimiter (comma, semicolon, tab, pipe), accepts decimal commas, a UTF-8 BOM and Windows (cp1252) files, works with in-memory input, and error messages list the columns that were found (#127; based on the approach in #138 by @MM071022)
- Security: forced patched `minimatch` (>=11.0.5) and `glob` (>=14.0.4) for the mobile app's transitive dependencies via npm `overrides`, resolving two moderate Dependabot alerts (GHSA-g3hv-75wg-m249, GHSA-3g3m-2fjr-6pw4); mobile tests and the Android bundle verified
- Readings that are NaN or infinite are rejected with a clear error (HTTP 422 on both `/analyse` and `/export/dhis2`) instead of reporting a NaN potency
- Out-of-order or duplicate timestamps are now rejected (`ValueError` / HTTP 422) instead of producing negative degradation
- MKT is now time-weighted when timestamps are supplied
- Freeze-event detection and freeze-damage accounting now share one threshold (0 °C, `FREEZE_THRESHOLD_C`)
- Decision uses P(potency ≥ the vaccine's own threshold) instead of the 0.80/0.67 buckets
- CLI: crash on logging gaps, only 8 of 12 vaccines accepted, and `--json` serialising the `Decision` enum as a raw class dict
- Mobile: duplicate/mismatched dependency versions; added missing `@react-native-picker/picker` and `babel-preset-expo`; aligned to Expo SDK 57
- API version now comes from package metadata; pydantic v2 idioms; correct posterior-mean potency
- Build: invalid `build-backend`, conflicting `setup.py` removed; CI now installs API/PDF dependencies and runs the mobile tests

### Changed
- Installation is now modular: the core install no longer pulls in Streamlit, Plotly, Matplotlib, ReportLab or FastAPI; use the `web`, `api`, `dev` and `research` extras (`pip install -e ".[web,api,dev]"`). `requirements.txt` now just installs `-e .[web,api,dev]`. Thanks @nanjundachitra100-del (#103)
- Monte Carlo is vectorised (about 7× faster)
- CI: Python 3.11/3.12 matrix, concurrency control, mobile Jest job

- Freeze damage accumulator: first-order freeze kinetics in `core/arrhenius.py`, applied to all freeze-sensitive vaccines (DPT, HepB, IPV, PCV, Typhoid, MenA)
- QR code scanner in the mobile app for Berlinger Fridge-tag logger IDs (camera-based)
- VACCINE_DB expanded from 8 to 12 UIP vaccines: added Yellow Fever (YF), Japanese Encephalitis (JE), Typhoid Vi-PS, and Meningitis A (MenA)

### Planned
- Real literature-sourced validation data for BCG, HepB, IPV, Rotavirus, PCV
- PyMC full Bayesian MCMC posterior as alternative to Monte Carlo
- eVIN API integration for national cold chain reporting

---

## [0.1.0] — 2026-09-13

### Added

**Scientific Engine (`core/`)**
- `arrhenius.py` — Arrhenius degradation integrator using trapezoidal rule; `k(T) = A·exp(-Ea/RT)`. Includes segment attribution (fraction of total degradation per time interval), WHO Mean Kinetic Temperature (MKT) computation, and `derive_A_from_shelf_life()` utility.
- `bayesian.py` — Monte Carlo uncertainty propagation (5,000 samples by default). Samples `Ea ~ Normal(μ, σ)`, `ln(A) ~ Normal(ln(A_mean), σ_lnA)`, and sensor noise `ε ~ Normal(0, 0.5°C)`. Returns full posterior summary with 90%/95% credible intervals.
- `decision.py` — Decision engine mapping `P(potency > threshold)` to USE/INVESTIGATE/DISCARD with natural-language explanation and SHA-256 audit hash.
- `vaccine_params.py` — `VaccineParams` dataclass and `VACCINE_DB` with all 8 India UIP vaccines (DPT, OPV, MMR, BCG, HepB, IPV, Rotavirus, PCV). All A values correctly derived from labeled shelf-life specifications using the round-trip formula.
- `utils.py` — `run_analysis()` top-level pipeline; CSV/JSON parsing; freeze event and logging gap detection; input validation.

**Web Application**
- Streamlit 3-state UI: input form → processing → results
- Color-coded USE/INVESTIGATE/DISCARD decision banner
- Plotly temperature timeline with excursion highlighting
- Monte Carlo potency distribution chart with 90% CI band
- Segment attribution breakdown expander
- PDF audit report download

**Mobile Application**
- React Native + Expo offline-first Android app
- Full JavaScript port of the scientific engine (`arrhenius.js`) with 1,000-sample Monte Carlo
- Box-Muller Gaussian sampling (no external RNG library)
- English / Hindi language toggle via `LangContext`
- Screens: InputScreen, ProcessingScreen, ResultsScreen
- Components: DecisionBanner, PotencyChart, TemperatureTimeline

**CLI**
- `coldguard_cli.py` — Command-line runner with `--input`, `--vaccine`, `--initial-potency`, `--samples`, `--logger-accuracy`, `--output`, `--json` flags
- Color-coded terminal output with potency estimate, CI, segment attribution

**Test Suite**
- 37 tests across 4 modules: `test_arrhenius.py` (8), `test_bayesian.py` (7), `test_decision.py` (8), `test_scenarios.py` (14)
- All 10 synthetic cold chain scenarios tested end-to-end

**Data**
- 10 synthetic temperature CSV scenarios: normal cold storage, brief/extended excursion, multiple excursions, near-freeze, logging gap, transport, outreach, freeze event, worst-case
- Demo scenario: `data/raw/demo_dpt_power_outage.csv` (DPT, 11h at 14.3°C)
- Validation datasets for DPT, OPV, and Measles (MMR)
- `data/parameters/vaccine_arrhenius_db.json`

**Simulation**
- `simulation/cold_chain_generator.py` — `ColdChainProfile` dataclass; District, PHC, and Outreach scenario profiles
- `simulation/protocol_comparison.py` — ColdGuard vs MKT vs VVM, FDR/FUR metrics, McNemar's test

**Validation**
- `validation/literature_validation.py` — round-trip validation against published stability data
- `validation/calibration_analysis.py` — coverage probability, RMSE, MAE, Bland-Altman

**Notebooks**
- `01_arrhenius_exploration.ipynb` — Arrhenius rate curves for all 8 vaccines
- `02_parameter_derivation.ipynb` — A value derivation from shelf-life
- `03_validation_analysis.ipynb` — Scenario-level validation analysis
- `04_simulation_study.ipynb` — 1,000-scenario ColdGuard vs MKT vs VVM comparison
- `05_paper_figures.ipynb` — Generates all publication-ready figures

**Research Paper Skeleton**
- `paper/main.tex` — Full 7-section LaTeX paper with equations, parameter tables, figure placeholders
- `paper/references.bib` — WHO/GPV/98.07, WHO/IVB/06.10, ICH Q1E, Matthias et al.

**Documentation**
- `docs/SCIENCE.md` — Arrhenius derivation, Bayesian uncertainty propagation, decision logic, vaccine parameter table with primary sources
- `docs/API.md` — Complete public API reference for `core/`
- `docs/USER_GUIDE.md` — Step-by-step guide for ANMs and cold chain officers

**CI/CD & Open Source**
- `.github/workflows/test.yml` — GitHub Actions CI: 37 tests + CLI smoke test on every push/PR
- `.github/dependabot.yml` — Automated dependency security updates
- Issue templates: bug report, feature request, vaccine addition
- Pull request template
- `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`
- `ARCHITECTURE.md` — Repository context: design decisions, invariants, dev setup

### Initial Contributors
- [Santhosh-zeta](https://github.com/Santhosh-zeta) — Project creator and lead developer

---

[Unreleased]: https://github.com/Santhosh-zeta/ColdGuard/compare/v0.2.1...HEAD
[0.2.1]: https://github.com/Santhosh-zeta/ColdGuard/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/Santhosh-zeta/ColdGuard/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/Santhosh-zeta/ColdGuard/releases/tag/v0.1.0
