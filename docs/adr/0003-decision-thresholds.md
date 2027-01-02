# 0003: Decision Thresholds (`USE > 0.90`, `INVESTIGATE > 0.70`)

- **Status:** Accepted
- **Date:** 2026-12-10
- **Related Code:** [`core/decision.py`](../../core/decision.py), [`core/bayesian.py`](../../core/bayesian.py), [`docs/SCIENCE.md`](../SCIENCE.md), [`ARCHITECTURE.md`](../../ARCHITECTURE.md)

## Context

Cold-chain health workers need an immediate, actionable batch disposition rather than raw probability tables. At the same time, vaccine disposition carries asymmetric risks: administering a sub-potent dose leaves a patient unprotected, while discarding viable vials wastes scarce public-health supply. ColdGuard therefore maps the Monte Carlo probability `p_ok = P(potency >= min_potency_threshold)` (where `min_potency_threshold` is `80%` for most vaccines and `67%` for OPV) into a three-state recommendation (`USE`, `INVESTIGATE`, `DISCARD`).

## Decision

Apply fixed risk-tiered probability thresholds in `make_decision()` (`core/decision.py`):

- `p_ok > 0.90` -> **`USE`**: high confidence that the batch remains above minimum potency (still advises checking the Vaccine Vial Monitor, VVM).
- `0.70 < p_ok <= 0.90` -> **`INVESTIGATE`**: borderline uncertainty; directs the worker to check VVM status, inspect vials, and consult a cold-chain supervisor.
- `p_ok <= 0.70` -> **`DISCARD`**: substantial likelihood of sub-potent stock; advises against administration.

Add one operational override in Python (`core/decision.py`): if `logging_gaps` contains any unmonitored gap longer than `MAX_UNMONITORED_GAP_HOURS` (`24.0` hours), an automatic `USE` decision is capped to `INVESTIGATE` because an excursion could have occurred while the logger was offline.

### Alternatives Considered

- **Binary decision (`USE` / `DISCARD`):** Simpler, but forces premature disposal of borderline batches that could safely be resolved with a VVM check or supervisor review.
- **Cost-weighted expected-loss thresholds:** Mathematically optimal when false-`USE` and false-`DISCARD` costs are quantified, but requires health-system-specific loss ratios (disease severity, outbreak status, stock scarcity) that are not yet established in ColdGuard.
- **Point-estimate cutoff (`mean_potency >= threshold`):** Ignores estimation uncertainty, allowing a batch with a 50% chance of failure to be marked `USE`.

## Consequences

### Cost-weighted analysis update (2027-01-02)

The reproducible synthetic analysis in
[`simulation/threshold_cost_analysis.py`](../../simulation/threshold_cost_analysis.py)
and its generated tables in [`simulation/results/`](../../simulation/results/threshold_cost_summary.md)
evaluated threshold pairs across 90 shared scenarios, multiple asymmetric
cost ratios, review costs and ±10% Ea cases. The scenario set showed different
false-discard and disposition rates by vaccine. The apparent lowest-cost
thresholds were sensitive to the selected cost assumptions and discrete
synthetic sample; costs are not calibrated to a health system and scenarios
are not clinical validation data. Accordingly, this analysis does not justify
a production threshold change. Keep 0.90/0.70 pending real assay validation,
larger studies and locally justified cost inputs. Ea sensitivity recalculates
A to preserve the specified shelf life at each vaccine's reference
temperature.

### Positive

- Conservative on patient safety (requires >90% probability before recommending `USE`) while creating a `70%-90%` buffer (`INVESTIGATE`) to avoid unnecessary wastage.
- Easy to explain to non-technical health workers and aligned with the reported 90% confidence interval (`ci_90`).
- In Python (`core/decision.py`), the 24-hour unmonitored-gap cap prevents silent data loss from producing a false `USE`.

### Negative / Known Weaknesses

- **24-hour gap cap is Python-only:** `MAX_UNMONITORED_GAP_HOURS` (`24.0` hours) is enforced only in `core/decision.py`; the mobile engine's `makeDecision` has no gap check, so offline mobile runs will not cap `USE` to `INVESTIGATE` after long unmonitored gaps.
- **Heuristic, not cost-weighted:** Fixed `0.90` and `0.70` cutoffs do not adapt to differing clinical or supply trade-offs (e.g., routine immunization vs. outbreak shortage). A formal cost-weighted decision analysis is tracked as future work.
- **Uniform across vaccines:** Every vaccine shares the same probability cutoffs despite differing disease risks and replacement costs.
- **Hard boundary cliffs:** Borderline batches (e.g., `p_ok = 0.901` vs. `0.899`) flip decisions sharply and can be sensitive to Monte Carlo sampling noise, especially at `1,000` mobile samples.
- **Depends on uncalibrated priors:** Current validation data in `data/validation/*.csv` is synthetic (`model_adequate=False` in repo calibration), so `p_ok` should be treated as a modeled risk indicator rather than a clinically calibrated probability until validated against real assay data.
