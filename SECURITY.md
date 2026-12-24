# Security Policy

## Supported Versions

| Version | Supported |
|---------|-----------|
| 0.2.x (current) | ✅ Yes |
| 0.1.x | ❌ No: update to 0.2.x |

## Scope

ColdGuard is a decision support tool for vaccine cold chain management. Security is important here for two reasons:

1. **Data integrity** — Temperature logs and analysis results feed into vaccine discard/use decisions. Tampered inputs or outputs could affect patient safety.
2. **Audit trail** — ColdGuard generates a canonical v2 SHA-256 audit record and hash (`audit_record` + `audit_hash`) binding schema version, engine version, vaccine key + parameter digest, SHA-256 digests of the little-endian float64 input arrays, `n_mc_samples`, `seed`, `logger_accuracy_C`, `initial_potency`, decision, and rounded posterior summary. The hash proves **integrity and reproducibility** against matching inputs/parameters — **not cryptographic authenticity or origin** unless signed externally. Any vulnerability that allows hash collision or spoofing is a serious issue.

## Reporting a Vulnerability

**Please do not report security vulnerabilities through public GitHub Issues.**

Instead, use GitHub's private reporting: **Security tab -> Report a vulnerability** on this repository. If that is unavailable, email **iamsanthosh2425@gmail.com**.

Include in your report:
- Description of the vulnerability
- Steps to reproduce
- Potential impact
- Suggested fix (if you have one)

You will receive an acknowledgement within 48 hours and a full response within 7 days.

## What Qualifies as a Security Issue

- Input injection via malicious CSV/JSON temperature logs
- Hash collision or spoofing in the audit hash (`core/decision.py`)
- Any vulnerability that could cause ColdGuard to output a USE decision for a genuinely degraded vaccine (False Use Rate manipulation)
- Dependency vulnerabilities in numpy, scipy, pandas, streamlit, or React Native packages

## What Does Not Qualify

- Bugs that cause incorrect potency estimates due to wrong kinetic parameters (use a regular bug report)
- UI/UX issues in the web or mobile app
- Performance issues

## Supply-chain safeguards

- Every GitHub Action is pinned to a full commit SHA; Dependabot proposes updates.
- CI runs CodeQL, dependency review, secret scanning, OpenSSF Scorecard and a hidden-code guard (`scripts/check_no_hidden_code.py`) that rejects very long lines, hidden Unicode and install-time `node <file>` hooks.
- CI installs mobile dependencies with `npm ci --ignore-scripts`.
- Contributors: never run `npm start`/`npm test` from an untrusted branch on a machine holding credentials. Review `package.json` scripts and `babel.config.js` in PRs first.

## Dependency Updates

Dependabot is configured to automatically open PRs for dependency security updates. See [.github/dependabot.yml](.github/dependabot.yml).
