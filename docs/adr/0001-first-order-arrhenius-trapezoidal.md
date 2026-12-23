# 0001: First-Order Arrhenius Kinetics with Trapezoidal Integration

- **Status:** Accepted
- **Date:** 2026-12-10
- **Related Code:** [`core/arrhenius.py`](../../core/arrhenius.py), [`core/vaccine_params.py`](../../core/vaccine_params.py), [`docs/SCIENCE.md`](../SCIENCE.md)

## Context

ColdGuard estimates remaining vaccine potency from discrete field temperature logs (timestamps in Unix seconds and readings in degrees Celsius). Cold-chain temperature logs often have irregular intervals and sudden excursions (such as power outages), and health workers need to know not only how much potency remains, but which excursion caused the loss. At the same time, primary multi-temperature assay datasets are rarely published in full for WHO EPI vaccines, so the model must work with published activation-energy (`Ea`) ranges and labeled shelf-life specifications.

## Decision

Model thermal degradation using **first-order Arrhenius kinetics** integrated over the recorded temperature trajectory with the **trapezoidal rule**:

- Compute the rate constant in Kelvin (`T_K = T_C + 273.15`) using `k(T) = A * exp(-Ea / (R * T_K))` with `R = 8.314 J/(mol*K)` (`arrhenius_k()`).
- Derive the pre-exponential factor `A` from labeled shelf-life specifications (`derive_A_from_shelf_life()`) when `A` is not published directly.
- Integrate cumulative degradation `D = sum(0.5 * (k_i + k_{i+1}) * dt_hours)` across consecutive readings (`integrate_degradation()`), yielding remaining potency `P = P_0 * exp(-D)` (`compute_potency()`).
- Record per-interval contributions via `compute_segment_attribution()` so `degradation_fraction` sums to `1.0` and pinpoints the worst excursion.
- Handle freeze damage separately via `compute_freeze_damage_fraction()` for freeze-sensitive vaccines, multiplying the freeze retention factor into the thermal potency estimate.

### Alternatives Considered

- **WHO Mean Kinetic Temperature (MKT):** Collapses an entire log into a single equivalent temperature (`compute_mkt()`, `mkt_potency_estimate()`). Kept strictly as a baseline comparison because standard MKT assumes a single default `Ea` (83 kJ/mol), provides no uncertainty interval, and loses per-segment attribution.
- **Left/right Riemann sum (piecewise-constant `k(T)`):** Simpler, but introduces directional bias during rising or falling temperature ramps. Trapezoidal averaging is symmetric and second-order accurate at negligible extra cost.
- **Higher-order / multi-step kinetic models or adaptive ODE solvers:** Better able to capture biphasic or complex biological decay, but require multi-parameter assay data that is not available across the supported vaccine catalog.

## Consequences

### Positive

- Requires only two kinetic parameters per vaccine (`Ea` and shelf-life-derived `A`), matching available WHO literature (WHO/IVB/06.10, WHO/GPV/98.07, ICH Q1E).
- Naturally handles irregular logging intervals and produces exact per-segment degradation attribution for plain-language explanations.
- Simple enough to mirror identically in the offline JavaScript mobile engine (`mobile_app/src/engine/arrhenius.js`).

### Negative / Assumptions

- Assumes a single first-order thermal degradation pathway with temperature-independent `Ea` and `A`; ignores multi-phase kinetics, light, and humidity effects.
- Linearly averaging `k(T)` between endpoints can slightly overestimate degradation across wide temperature swings or long gaps because `k(T)` is convex in `T`.
- `Ea` values come from published ranges rather than independently fitted primary stability data, and freeze damage currently relies on an unfitted placeholder rate (`_FREEZE_DAMAGE_RATE = 0.5 hr^-1` below `0.0 C`).
