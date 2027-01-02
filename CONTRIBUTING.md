# Contributing to ColdGuard

Thank you for helping. ColdGuard estimates vaccine potency after cold-chain excursions, so a careful contribution here can keep a potent vaccine in use or an under-potent one out of a child's arm. This guide takes you from a fork to a merged pull request.

**Contents**

- [Ways to contribute](#ways-to-contribute)
- [Picking and claiming an issue (WOCS)](#picking-and-claiming-an-issue-wocs)
- [From fork to merged PR](#from-fork-to-merged-pr)
- [The checks CI runs](#the-checks-ci-runs)
- [Project rules](#project-rules)
- [Recipes: a new vaccine, a new language](#recipes-a-new-vaccine-a-new-language)
- [Review and response times](#review-and-response-times)
- [Staying in sync with main](#staying-in-sync-with-main)
- [AI usage policy](#ai-usage-policy)
- [Research paper authorship](#research-paper-authorship)
- [Getting help](#getting-help)

---

## Ways to contribute

| You are | You could |
|---------|-----------|
| A developer | Pick a [`level 1`](https://github.com/Santhosh-zeta/ColdGuard/labels/level%201), [`level 2`](https://github.com/Santhosh-zeta/ColdGuard/labels/level%202) or [`level 3`](https://github.com/Santhosh-zeta/ColdGuard/labels/level%203) issue |
| A translator or native speaker | Review or add a language in `mobile_app/src/i18n/` ([#65](https://github.com/Santhosh-zeta/ColdGuard/issues/65), [#66](https://github.com/Santhosh-zeta/ColdGuard/issues/66)) |
| A pharmacist, chemist or statistician | Check kinetic parameters, find real stability data ([#4](https://github.com/Santhosh-zeta/ColdGuard/issues/4), [#20](https://github.com/Santhosh-zeta/ColdGuard/issues/20)), review the uncertainty model |
| A health worker or cold-chain officer | Tell us what is confusing in the [user guide](docs/USER_GUIDE.md) or the app, or share an anonymised logger export with the [logger format form](https://github.com/Santhosh-zeta/ColdGuard/issues/new?template=logger_format.yml) |
| A writer | Improve the docs; [#112](https://github.com/Santhosh-zeta/ColdGuard/issues/112), [#92](https://github.com/Santhosh-zeta/ColdGuard/issues/92), [#93](https://github.com/Santhosh-zeta/ColdGuard/issues/93) and [#100](https://github.com/Santhosh-zeta/ColdGuard/issues/100) are open |

Found a bug or have an idea? Use one of the [issue forms](https://github.com/Santhosh-zeta/ColdGuard/issues/new/choose). Found a security problem? Do **not** open an issue: follow [SECURITY.md](SECURITY.md).

---

## Picking and claiming an issue (WOCS)

ColdGuard takes part in Winter of Code Social 2026. Issues carry the `wocs` label and one difficulty level:

| Label | Scope | Before you start |
|-------|-------|------------------|
| `level 1` | Docs, translations, small fixes, single tests | Just claim it |
| `level 2` | A feature or component touching a few files | Claim it; ask in the issue if the acceptance criteria are unclear |
| `level 3` | Architecture, research or cross-cutting work | Claim it, then post a short plan (approach, files, tests, risks) or open a draft PR, and wait for a maintainer's go-ahead before writing most of the code |

How claiming works:

1. Find an issue with **no assignee**. Read the whole thread, including the maintainer's comments.
2. Comment `/assign` or "I'd like to work on this". A maintainer assigns the **first person to ask**. There is no bot, so wait to be assigned before you start.
3. Hold **one issue at a time**. Ask for the next one after your PR is merged or closed.
4. If you get stuck, say so in the issue. Asking early is better than going quiet.
5. If there is no PR or update for 7 days, a maintainer will check in, and may reassign the issue if you no longer have time. You can always hand it back with a comment.

**If two people want the same issue:** the first comment wins. A PR for an issue assigned to someone else will not be merged ahead of theirs, so please pick another issue rather than racing. If the work splits naturally (for example, two languages or two vaccines), ask the maintainer to split the issue. If you see a duplicate PR, mention it politely and let the maintainer decide.

Not sure which issue to pick? Ask in [Discussions](https://github.com/Santhosh-zeta/ColdGuard/discussions) with a line about your skills.

---

## From fork to merged PR

### 1. Fork and clone

```bash
# Fork on GitHub first, then:
git clone https://github.com/<your-username>/ColdGuard.git
cd ColdGuard
git remote add upstream https://github.com/Santhosh-zeta/ColdGuard.git
```

If you forked **before 2026-12-10**, read [UPGRADING.md](UPGRADING.md) first and re-sync (see [Staying in sync with main](#staying-in-sync-with-main)).

### 2. Set up

**Python** (3.11, 3.12 or 3.13):

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ".[web,api,dev]"                         # engine + web app + API + test tools
PYTHONPATH=. python -m pytest tests/ -q                 # should pass on a fresh clone
```

The extras are `web` (Streamlit, Plotly, Matplotlib, ReportLab), `api` (FastAPI, Uvicorn, Pydantic), `dev` (pytest, httpx, ruff, mypy, Hypothesis, Jupyter) and `research` (PyMC, ArviZ). `pip install -r requirements.txt` is the same as `pip install -e ".[web,api,dev]"`.

**Mobile app** (only if your issue touches `mobile_app/`; CI uses Node.js 22):

```bash
cd mobile_app
npm ci                  # installs exactly what package-lock.json pins
npx jest                # unit tests, including i18n key parity
npx expo start          # run on a phone with Expo Go
```

Before running `npm` in a checkout you did not just clone, check that `mobile_app/package.json` has no unexpected `preinstall`, `postinstall` or `start` scripts and that `mobile_app/babel.config.js` is a plain Babel config. [UPGRADING.md](UPGRADING.md) explains why.

### 3. Branch

```bash
git fetch upstream
git switch -c feat/58-fahrenheit-detection upstream/main
```

Name branches `<type>/<issue-number>-<short-description>`, with `type` one of `feat`, `fix`, `docs`, `test`, `refactor`, `i18n`, `chore`, `perf`, `data`.

### 4. Make the change

- Keep the PR to the one issue. Unrelated clean-ups go in a separate PR.
- Every new feature needs a test, and every bug fix needs a regression test.
- If you change a public function, the CLI or an API field, update [docs/API.md](docs/API.md) or the [README](README.md) in the same PR.
- Add a line to `CHANGELOG.md` (see [Changelog](#changelog)).

### 5. Run the checks locally

Run what CI runs (details in [The checks CI runs](#the-checks-ci-runs)):

```bash
PYTHONPATH=. python -m pytest tests/ -v --tb=short
ruff check core/ api/ tests/ simulation/ validation/ scripts/ coldguard_cli.py --select E,W,F --ignore E501
python -m mypy core/
python3 scripts/check_no_hidden_code.py
PYTHONPATH=. python coldguard_cli.py --input data/raw/demo_dpt_power_outage.csv --vaccine DPT --samples 500
```

### 6. Commit

Use [Conventional Commits](https://www.conventionalcommits.org/): `type(scope): summary`, in the imperative, under about 72 characters.

```
feat(cli): add --batch mode for a folder of CSVs
fix(arrhenius): use the vaccine's reference temperature for Rotavirus
docs(api): document the seed field on POST /analyse
test(scenarios): add a BCG extended-excursion scenario
i18n(ta): fix the INVESTIGATE banner wording
data(validation): add HepB stability points from WHO/GPV/98.07
```

Commit under your own name and email. Small, focused commits are easier to review than one large one.

### 7. Open the pull request

```bash
git push -u origin feat/58-fahrenheit-detection
```

Open a PR against `Santhosh-zeta/ColdGuard:main` and fill in the template. Put `Closes #<number>` in the description so the issue closes on merge. Open it as a **draft** if you want early feedback.

Workflows on PRs from forks need a maintainer's approval before they run, so a PR that shows "waiting for approval" is normal.

### 8. Review and merge

A maintainer reviews, may ask for changes, and merges when CI is green and the review is approved. Push follow-up commits to the same branch; do not open a new PR. PRs are usually squash-merged, so the PR title should itself be a good conventional-commit message.

### Changelog

Add one line under `## [Unreleased]` in [CHANGELOG.md](CHANGELOG.md), in the right subsection (`Added`, `Changed`, `Fixed`, `Removed`, `Security`), ending with the issue number:

```markdown
### Added
- CLI: `--batch DIR` analyses every CSV in a folder and prints a summary table (#86)
```

Purely internal changes with no user-visible effect (a test refactor, a CI tweak) may skip this; say so in the PR.

---

## The checks CI runs

Every PR to `main` runs these workflows. All must pass before merge.

| Workflow | Job | Command |
|----------|-----|---------|
| [`test.yml`](.github/workflows/test.yml) | `test` (Python 3.11, 3.12, 3.13) | `pip install -r requirements.txt`, then `PYTHONPATH=. python -m pytest tests/ -v --tb=short` |
| | | CLI smoke test: `PYTHONPATH=. python coldguard_cli.py --input data/raw/demo_dpt_power_outage.csv --vaccine DPT --samples 500` |
| | `guard` | `python3 scripts/check_no_hidden_code.py` |
| | `audit` | `pip install pip-audit && pip-audit -r requirements-api.txt` |
| | `mobile` (Node 22, in `mobile_app/`) | `npm ci --no-audit --no-fund --ignore-scripts`, then `npx jest --ci --passWithNoTests` (`npm audit` also runs but does not block yet) |
| [`lint.yml`](.github/workflows/lint.yml) | `ruff` | `ruff check core/ api/ tests/ simulation/ validation/ scripts/ coldguard_cli.py --select E,W,F --ignore E501` |
| | `mypy` | `pip install -e . mypy scipy-stubs pandas-stubs types-python-dateutil`, then `python -m mypy core/` |
| | `hidden-code` | `python3 scripts/check_no_hidden_code.py` |
| [`secret-scan.yml`](.github/workflows/secret-scan.yml) | `gitleaks` | Scans the history for committed secrets |
| [`dependency-review.yml`](.github/workflows/dependency-review.yml), [`codeql.yml`](.github/workflows/codeql.yml) | | Dependency and code security analysis |

`web_app/` is not linted by CI yet ([#62](https://github.com/Santhosh-zeta/ColdGuard/issues/62)); please keep it clean with `ruff check web_app/` anyway. `black` is installed by the `dev` extra, but formatting is not enforced; match the style of the file you are editing.

---

## Project rules

These apply to every PR. Reviewers will ask for changes if they are not met.

### Science needs citations

Any change to kinetic parameters, decision thresholds, the freeze model, the uncertainty model or validation data must cite a **primary source** in the PR description: a WHO document number, a DOI, or a manufacturer package insert. Say what the old value was, what the new value is, and why. Values taken from an AI tool, a blog or memory are not accepted. Validation data goes in `data/validation/` as CSV with the columns `temperature_celsius,time_hours,potency_fraction,source_doi`; keep real measurements clearly separate from the existing synthetic rows.

### Python and JavaScript must agree

The mobile app's engine (`mobile_app/src/engine/arrhenius.js`) is a port of `core/`. If you change the maths or the decision logic in one, change the other in the same PR, and run the same scenario through both. Vaccine parameters live in three places (`core/vaccine_params.py`, `data/parameters/vaccine_arrhenius_db.json`, `mobile_app/src/engine/arrhenius.js`), and `tests/test_parameter_consistency.py` fails if they drift. Inside `core/`, temperatures are converted to Kelvin at the boundary and stay in Kelvin.

### Translations: keys must match `en.js`

- `mobile_app/src/i18n/en.js` is the source of truth. Every language file must have **exactly the same keys**, including nested ones such as `vaccines.*`: nothing missing, nothing extra.
- Add a new English string to `en.js` **and** every other language file in the same PR. If you cannot translate it, copy the English text and say so in the PR so a native speaker can follow up.
- Do not rename or remove a key without updating every file and every use in `mobile_app/src/`.
- Decision words (USE, INVESTIGATE, DISCARD) and vaccine names must be medically accurate. Prefer the terms used in official state or national immunisation material, and name your reference in the PR.
- Parity is checked by `mobile_app/src/__tests__/i18n.test.js` (Jest) and `tests/test_i18n.py` (pytest).
- Bidirectional and zero-width control characters are rejected by `scripts/check_no_hidden_code.py`, except ZWNJ and ZWJ in Indic-script translation files.

### Privacy: no patient or facility data

Temperature logs can identify health facilities, and analysis results can be linked to patients. So:

- Never write CSV contents, temperatures, labels, facility names or IDs, DHIS2 `org_unit` values or any patient information to **logs**, error messages returned to clients, **metric labels** or **job metadata**. Log counts, durations and error types instead.
- Test fixtures and sample files must be synthetic or fully anonymised. Do not commit real logger exports that carry device serial numbers, facility names or locations.
- Screenshots in PRs must not show real facility or patient data.

### Security

- Do not add install-time scripts (`preinstall`, `postinstall`, `prepare`, or a `start` that runs a local file), and do not change `mobile_app/babel.config.js` or add a `metro.config.js` without explaining why in the PR. These files are owned by the maintainer in [CODEOWNERS](.github/CODEOWNERS).
- No secrets, tokens or credentials in the diff. No `eval`, `new Function` or code fetched at run time.
- New dependencies need a reason in the PR description. Prefer the standard library or an existing dependency.

### Code style

- Python: `ruff` as configured in `pyproject.toml` (line length 100). Type hints on public functions in `core/` (checked by mypy). Comments explain *why*, not *what*.
- JavaScript: follow the surrounding code. Keep the engine free of UI imports.
- Keep public APIs in `core/` backward compatible; if a breaking change is unavoidable, call it out in the PR and the changelog.

---

## Recipes: a new vaccine, a new language

### Add a vaccine

1. Open a [vaccine addition](https://github.com/Santhosh-zeta/ColdGuard/issues/new?template=vaccine_addition.yml) issue with a primary source for every parameter, and wait for agreement.
2. Add a `VaccineParams` entry to `VACCINE_DB` in `core/vaccine_params.py`, deriving `A` from the labelled shelf life with `derive_A_from_shelf_life()`.
3. Add the same values to `data/parameters/vaccine_arrhenius_db.json` and to `VACCINE_DB` in `mobile_app/src/engine/arrhenius.js`.
4. Add the vaccine name to `vaccines` in `mobile_app/src/i18n/en.js` and every other language file.
5. Add a scenario CSV in `data/raw/` and a test in `tests/test_scenarios.py`.
6. Run the full test suite; `tests/test_parameter_consistency.py` must pass.

### Add a language

1. Copy `mobile_app/src/i18n/en.js` to `<code>.js` (an ISO 639-1 code such as `mr` or `gu`) and translate every value. Keep the keys unchanged.
2. Register it in `TRANSLATIONS` in `mobile_app/src/i18n/useTranslation.js` and in `LANGUAGES` / `NEXT_LANG_LABELS` in `mobile_app/App.js`.
3. Add it to `LANGUAGES` in `mobile_app/src/__tests__/i18n.test.js` and to the language list in `tests/test_i18n.py`.
4. Run `npx jest` in `mobile_app/` and `PYTHONPATH=. python -m pytest tests/test_i18n.py`.
5. Add screenshots of the main screens to the PR, and say who reviewed the wording.

The Odia PR (#158) is a good example to follow.

---

## Review and response times

- **Issues and claims**: a maintainer usually replies within 2 days.
- **PRs**: first review within 3 to 5 days. Bigger or scientific PRs can take longer; a polite ping on the PR after a week is welcome.
- **Your side**: please reply to review comments within a week, or say if you need more time.
- Reviews check correctness, tests, the rules above and whether the change fits the issue. Requests for changes are normal and not a judgement of you. If you disagree with a comment, say why; the discussion is part of the work.
- Scientific changes may need a second reviewer with domain knowledge.

---

## Staying in sync with main

`main` moves quickly during WOCS. Before you open a PR, and whenever GitHub shows a conflict:

```bash
git fetch upstream
git rebase upstream/main          # on your feature branch
# resolve conflicts, then:
PYTHONPATH=. python -m pytest tests/ -q
git push --force-with-lease
```

Please rebase rather than merging an old `main` into your branch.

**v0.2.0 security release.** v0.2.0 removed a malicious install-time loader from `mobile_app/`, and the history of `mobile_app/` changed. If your fork or branch predates 2026-12-10, follow [UPGRADING.md](UPGRADING.md): sync your fork's `main`, rebase or recreate your branch on it, check that `git diff upstream/main -- mobile_app/package.json mobile_app/babel.config.js` shows nothing unexpected, and do not run `npm` from an old checkout.

---

## AI usage policy

AI-assisted contributions are welcome, provided you stay fully responsible for the work:

- **Understand and test what you submit.** Run the code and the test suite yourself before opening a PR. You should be able to explain every change.
- **Disclose meaningful AI assistance** in the PR description (which tool, and what it helped with).
- **Verify scientific content against primary sources.** Parameters, stability data, thresholds and citations must never be taken from an AI tool without checking the original literature, because errors here can affect real vaccine decisions.
- **No unreviewed bulk or auto-generated PRs.** Low-effort, mass-produced or unexplained submissions will be closed.
- Maintainers may ask you to walk through your changes; PRs the author cannot explain may be declined.

These rules apply to everyone, including WOCS participants. Contributors who knowingly break them may have their contribution declined and may be reported to the programme organisers.

---

## Research paper authorship

Contributors who write sections of the ColdGuard paper, analyse simulation or validation results, or prepare figures or tables will be listed as co-authors.

Contributors who add or verify vaccine kinetic parameters will be acknowledged in the paper.

To contribute, comment on [issue #99](https://github.com/Santhosh-zeta/ColdGuard/issues/99) with the section you would like to work on. Keep each pull request focused on one section.

---

## Getting help

- Questions about an issue: comment on the issue.
- General questions and ideas: [GitHub Discussions](https://github.com/Santhosh-zeta/ColdGuard/discussions).
- Design and invariants: [ARCHITECTURE.md](ARCHITECTURE.md), [docs/SCIENCE.md](docs/SCIENCE.md) and the [ADRs](docs/adr/README.md).
- Conduct: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

Contributors are credited in the [changelog](CHANGELOG.md) entry for their change and in the GitHub contributors graph.
