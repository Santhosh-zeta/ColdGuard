# Upgrading to ColdGuard 0.2.0

0.2.0 is a security and quality release. **Please update, and do not keep working from an older checkout.**

## Security notice

A malicious install-time loader was found in `mobile_app` (`mobile_app/init`, plus an injected `mobile_app/babel.config.js`). It ran automatically on `npm start` and whenever Babel loaded the config (Metro, jest, the CI mobile job), downloaded code from a remote server and executed it. It has been removed in 0.2.0.

**If you ran `npm start`, `npm test`, `npx jest`, Metro or an Expo build inside `mobile_app` from this repository at any time since about 2026-11-11, treat that machine as potentially compromised:**

1. Rotate credentials that were available on it: GitHub/GitLab tokens, SSH keys, cloud and npm tokens, `.env` secrets and browser-saved passwords.
2. Review your shell history, cron jobs, startup items and running `node` processes.
3. If it was a CI runner, rotate every secret that job could read.

The Python package, API, web app and CLI did not contain the loader.

## Contributors with open PRs or forks

1. Sync your fork's `main` with upstream `main` (the history of `mobile_app` changed).
2. Rebase or recreate your branch on the new `main`, and check `git diff upstream/main -- mobile_app/package.json mobile_app/babel.config.js` shows nothing unexpected.
3. Do not run `npm` in `mobile_app` from an old checkout.

## Behaviour changes

- The API binds to `127.0.0.1` by default (`COLDGUARD_HOST` to change) and Docker Compose publishes on loopback only. It still has no authentication; use a reverse proxy.
- Results are reproducible by default (a seed is derived from the inputs and echoed). Pass `seed` to vary.
- A log with an unmonitored gap over 24 h no longer gets an automatic `USE`.
- Requests are size-limited; internal errors return a generic message.
- Validation CSVs are labelled synthetic; they are not laboratory measurements.
