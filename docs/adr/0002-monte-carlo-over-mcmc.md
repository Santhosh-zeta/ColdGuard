# 0002: Monte Carlo over MCMC for the Default Uncertainty Engine

- **Status:** Accepted
- **Date:** 2026-12-10
- **Related Code:** [`core/bayesian.py`](../../core/bayesian.py), [`mobile_app/src/engine/arrhenius.js`](../../mobile_app/src/engine/arrhenius.js), [`docs/SCIENCE.md`](../SCIENCE.md)

## Context

Published vaccine kinetic parameters (`Ea`, `A`) carry substantial uncertainty, and field data loggers have measurement error (modeled as `+-0.5 C`). Reporting a single point estimate can mislead health workers when a batch is near its potency limit. ColdGuard must quantify uncertainty fast enough for interactive web use and lightweight enough to run fully offline on Android devices in the React Native / Expo app, without requiring a remote server or heavy probabilistic programming dependencies.

## Decision

Use **forward Monte Carlo uncertainty propagation** as the default engine (`monte_carlo_potency_distribution()` in `core/bayesian.py`), rather than Markov Chain Monte Carlo (MCMC):

- Draw `Ea ~ Normal(Ea_mean, Ea_std)` and `ln(A) ~ Normal(ln(A), A_log_std)` (log-normal `A` to ensure positivity).
- Add independent Gaussian sensor noise `Normal(0, logger_accuracy_C)` (default `0.5 C`) to each temperature reading.
- Run `5,000` vectorized draws in Python using `np.random.default_rng()`, computing `k = exp(ln(A) - Ea / (R * T))` in log space in memory-bounded chunks (`2,000,000 / len(tc)`), and multiply by the deterministic freeze retention factor from observed temperatures.
- Mirror the same forward sampling logic in JavaScript (`mobile_app/src/engine/arrhenius.js`) using `1,000` samples and Box-Muller Gaussian sampling with zero external RNG libraries.
- Summarize samples in `compute_posterior_summary()` with mean, median, standard deviation, 90% and 95% intervals, and threshold-exceedance probabilities.

### Alternatives Considered

- **Full MCMC (e.g., PyMC, Stan, NumPyro):** Essential when fitting latent parameters to new potency assay measurements, but adds heavy compiled dependencies, slow per-run warmup/sampling latency, convergence diagnostics (`R-hat`, divergences), and cannot easily run offline inside a React Native mobile bundle.
- **Analytical error propagation (Delta method / first-order Taylor expansion):** Very fast, but breaks down under the strong exponential nonlinearity of the Arrhenius equation and cannot capture skewed potency distributions near the `[0, 1]` bounds.

## Consequences

### Positive

- Runs in milliseconds on desktop/web and remains viable offline on low-end Android phones with bounded RAM and no external MCMC runtime.
- Zero convergence failures, burn-in tuning, or chain diagnostics required for end users.
- Deterministic and testable when an explicit `rng = np.random.default_rng(seed)` is passed.

### Negative / What We Give Up

- Performs forward prior propagation rather than true Bayesian posterior updating; it cannot condition `(Ea, A)` on live laboratory potency assays without a separate inference workflow.
- Samples `Ea` and `ln(A)` independently, ignoring their real-world kinetic compensation correlation, which can overstate interval width.
- Models logger error as independent per-reading noise (`i.i.d.`), which averages out over long logs and misses systematic calibration offset or autocorrelated sensor drift.
- Introduces finite Monte Carlo variance near decision cutoffs, particularly at `1,000` samples on mobile.
