<!-- Thanks for contributing! Keep this short. Delete lines that do not apply. -->

Closes #

## What and why

<!-- One or two sentences: what changes, for whom, and why. -->

## How I tested it

<!-- Commands you ran and what you saw. For CLI or API changes, paste the relevant output. -->

## Screenshots

<!-- Required for web or mobile UI changes (before and after). No real facility or patient data. -->

## Checklist

- [ ] I was assigned the linked issue, and this PR covers only that issue
- [ ] Tests added or updated, and `PYTHONPATH=. python -m pytest tests/ -q` passes
- [ ] `ruff check core/ api/ tests/ simulation/ validation/ scripts/ coldguard_cli.py --select E,W,F --ignore E501` passes
- [ ] `python3 scripts/check_no_hidden_code.py` passes
- [ ] One line added under `## [Unreleased]` in `CHANGELOG.md` (or this is an internal-only change)
- [ ] Docs updated if behaviour, the CLI, the API or a public function changed

If it applies:

- [ ] **Mobile:** `npx jest` passes in `mobile_app/`; the JS engine matches `core/` if the maths changed
- [ ] **i18n:** every language file has exactly the same keys as `en.js`
- [ ] **UI:** screenshots attached above
- [ ] **Science:** primary source cited below (WHO document number, DOI or package insert) for any parameter, threshold, model or validation-data change
- [ ] **Privacy:** no CSV contents, temperatures, facility or patient identifiers in logs, metric labels, job metadata or fixtures
- [ ] **Security:** no new install scripts, no change to `mobile_app/package.json` scripts or `babel.config.js`, no secrets
- [ ] **AI assistance:** disclosed below (tool and what it helped with), per the [AI usage policy](https://github.com/Santhosh-zeta/ColdGuard/blob/main/CONTRIBUTING.md#ai-usage-policy)

## Scientific source / AI disclosure

<!-- Only if a box above needs it. -->
