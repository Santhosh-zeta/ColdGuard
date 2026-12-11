# Architecture Decision Records (ADRs)

This directory documents the key scientific and architectural decisions in ColdGuard using a lightweight [MADR](https://adr.github.io/madr/)-style format. Each record captures the context, chosen approach, alternatives considered, and known trade-offs, cross-checked against the implementation in `core/` and [`docs/SCIENCE.md`](../SCIENCE.md).

## Index

| ADR | Title | Status | Key Code |
| --- | --- | --- | --- |
| [0001](0001-first-order-arrhenius-trapezoidal.md) | First-order Arrhenius kinetics with trapezoidal integration | Accepted | [`core/arrhenius.py`](../../core/arrhenius.py) |
| [0002](0002-monte-carlo-over-mcmc.md) | Monte Carlo over MCMC for the default uncertainty engine | Accepted | [`core/bayesian.py`](../../core/bayesian.py) |
| [0003](0003-decision-thresholds.md) | Decision thresholds (`USE > 0.90`, `INVESTIGATE > 0.70`) | Accepted | [`core/decision.py`](../../core/decision.py) |

## Adding a new ADR

1. Copy the structure from an existing ADR and increment the four-digit prefix (`0004-...md`).
2. Keep each ADR concise (target one page or less) with `Status`, `Context`, `Decision`, and `Consequences`.
3. Verify all equations, defaults, and caveats against `core/` and `docs/SCIENCE.md`, and link directly to the relevant files.
4. Add the new entry to the index table above and reference it from [`ARCHITECTURE.md`](../../ARCHITECTURE.md) if it affects top-level design.
