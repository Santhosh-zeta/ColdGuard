"""Reproducible cost-weighted analysis of ColdGuard decision cut-offs.

Run from the repository root with ``PYTHONPATH=. python -m simulation.threshold_cost_analysis``.
The generated temperatures are fixed once; each vaccine and Ea scenario reuses
those same temperature histories for every pair of decision thresholds.
"""

from __future__ import annotations

import csv
import math
from dataclasses import replace
from pathlib import Path

import numpy as np

from core.arrhenius import compute_potency, compute_freeze_damage_fraction
from core.bayesian import monte_carlo_potency_distribution
from core.vaccine_params import R_GAS, VACCINE_DB, VaccineParams
from simulation.cold_chain_generator import (
    INDIA_DISTRICT,
    INDIA_OUTREACH,
    INDIA_PHC,
    generate_scenario,
)

SEED = 790136
SCENARIOS_PER_PROFILE = 30
MC_SAMPLES = 200
USE_THRESHOLDS = (0.80, 0.85, 0.90, 0.95, 0.98)
INVESTIGATE_THRESHOLDS = (0.50, 0.60, 0.70, 0.80, 0.85)
FALSE_USE_COST_RATIOS = (5, 10, 20, 50)
REVIEW_COSTS = (0.05, 0.10, 0.25, 0.50)
PROFILES = (INDIA_DISTRICT, INDIA_PHC, INDIA_OUTREACH)
EA_CASES = (("Ea -10%", 0.90), ("baseline", 1.0), ("Ea +10%", 1.10))


def _preserve_reference_shelf_life(params: VaccineParams, ea: float) -> float:
    """Return A for ``ea`` while retaining the vaccine's reference shelf life."""
    k_ref = -math.log(params.min_potency_threshold) / params.shelf_life_hours
    return k_ref / math.exp(-ea / (R_GAS * params.ref_temp_K))


def _scenarios() -> list[tuple[str, np.ndarray, np.ndarray]]:
    rng = np.random.default_rng(SEED)
    rows = []
    for profile in PROFILES:
        for _ in range(SCENARIOS_PER_PROFILE):
            ts, temps = generate_scenario(profile, 7.0, rng)
            rows.append((profile.name, ts, temps))
    return rows


def _evaluate(
    params: VaccineParams,
    data: list[tuple[str, np.ndarray, np.ndarray]],
    ea_scale: float,
) -> list[dict[str, float | str | bool]]:
    varied_ea = params.Ea_mean * ea_scale
    varied = replace(params, Ea_mean=varied_ea, A=_preserve_reference_shelf_life(params, varied_ea))
    out = []
    for index, (profile, ts, temps) in enumerate(data):
        # A per-scenario RNG makes Monte Carlo draws repeatable and pairs them
        # across the threshold grid, which never regenerates potency results.
        samples = monte_carlo_potency_distribution(
            ts, temps, varied, n_samples=MC_SAMPLES,
            rng=np.random.default_rng(SEED + index * 1009 + int(ea_scale * 100)),
        )
        # Deterministic reference outcome, including freeze damage, defines
        # viable vs sub-potent for the reported conditional error rates.
        truth = compute_potency(ts, temps, varied.Ea_mean, varied.A)
        truth *= compute_freeze_damage_fraction(ts, temps, varied)
        out.append({"profile": profile, "p_ok": float(np.mean(samples >= params.min_potency_threshold)), "good": truth >= params.min_potency_threshold})
    return out


def _metrics(rows: list[dict[str, float | str | bool]], use: float, investigate: float) -> dict[str, float]:
    n = len(rows)
    good = [r for r in rows if r["good"]]
    bad = [r for r in rows if not r["good"]]
    decisions = ["USE" if r["p_ok"] > use else "INVESTIGATE" if r["p_ok"] > investigate else "DISCARD" for r in rows]
    false_use = sum(d == "USE" and not r["good"] for d, r in zip(decisions, rows))
    false_discard = sum(d == "DISCARD" and r["good"] for d, r in zip(decisions, rows))
    return {
        "false_use_rate": false_use / len(bad) if bad else 0.0,
        "false_discard_rate": false_discard / len(good) if good else 0.0,
        "use_rate": decisions.count("USE") / n,
        "investigate_rate": decisions.count("INVESTIGATE") / n,
        "discard_rate": decisions.count("DISCARD") / n,
    }


def main() -> None:
    data = _scenarios()
    metrics_rows = []
    cost_rows = []
    for vaccine, params in VACCINE_DB.items():
        for ea_label, ea_scale in EA_CASES:
            results = _evaluate(params, data, ea_scale)
            for use in USE_THRESHOLDS:
                for investigate in INVESTIGATE_THRESHOLDS:
                    if investigate >= use:
                        continue
                    m = _metrics(results, use, investigate)
                    metrics_rows.append({"vaccine": vaccine, "ea_case": ea_label, "use_threshold": use, "investigate_threshold": investigate, **m})
                    for ratio in FALSE_USE_COST_RATIOS:
                        for review_cost in REVIEW_COSTS:
                            decisions = ["USE" if r["p_ok"] > use else "INVESTIGATE" if r["p_ok"] > investigate else "DISCARD" for r in results]
                            total = sum(
                                (ratio if d == "USE" and not r["good"] else 1.0 if d == "DISCARD" and r["good"] else review_cost if d == "INVESTIGATE" else 0.0)
                                for d, r in zip(decisions, results)
                            ) / len(results)
                            cost_rows.append({"vaccine": vaccine, "ea_case": ea_label, "false_use_cost_ratio": ratio, "review_cost": review_cost, "use_threshold": use, "investigate_threshold": investigate, **m, "expected_cost": total})

    out_dir = Path(__file__).parent / "results"
    out_dir.mkdir(exist_ok=True)
    for name, rows in (("threshold_cost_metrics.csv", metrics_rows), ("threshold_cost_scenarios.csv", cost_rows)):
        with (out_dir / name).open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    # Compact report: baseline threshold metrics by vaccine and the globally
    # lowest-cost threshold pair for each cost setting and Ea sensitivity.
    with (out_dir / "threshold_cost_summary.md").open("w", encoding="utf-8") as f:
        f.write("# Cost-weighted decision threshold simulation\n\n")
        f.write(f"Seed: {SEED}; {len(data)} shared scenarios ({SCENARIOS_PER_PROFILE} per profile); {MC_SAMPLES} Monte Carlo samples per posterior. Costs are relative to wasting one viable dose. False-use cost is the stated multiple; each INVESTIGATE action incurs the stated review cost. No follow-up disposition cost is included.\n\n")
        f.write("## Current thresholds at baseline Ea\n\n| Vaccine | False-use | False-discard | USE | INVESTIGATE | DISCARD |\n|---|---:|---:|---:|---:|---:|\n")
        for vaccine in VACCINE_DB:
            m = next(r for r in metrics_rows if r["vaccine"] == vaccine and r["ea_case"] == "baseline" and r["use_threshold"] == .90 and r["investigate_threshold"] == .70)
            f.write(f"| {vaccine} | {m['false_use_rate']:.3f} | {m['false_discard_rate']:.3f} | {m['use_rate']:.3f} | {m['investigate_rate']:.3f} | {m['discard_rate']:.3f} |\n")
        f.write("\n## Lowest-cost thresholds by vaccine and cost assumption\n\n| Vaccine | Ea | False-use cost | Review cost | USE cutoff | INVESTIGATE cutoff | Expected cost |\n|---|---|---:|---:|---:|---:|---:|\n")
        for vaccine in VACCINE_DB:
            for ea_label, _ in EA_CASES:
                for ratio in FALSE_USE_COST_RATIOS:
                    for review_cost in REVIEW_COSTS:
                        candidates = [r for r in cost_rows if r["vaccine"] == vaccine and r["ea_case"] == ea_label and r["false_use_cost_ratio"] == ratio and r["review_cost"] == review_cost]
                        best = min(candidates, key=lambda r: (r["expected_cost"], r["use_threshold"], r["investigate_threshold"]))
                        f.write(f"| {vaccine} | {ea_label} | {ratio} | {review_cost:.2f} | {best['use_threshold']:.2f} | {best['investigate_threshold']:.2f} | {best['expected_cost']:.3f} |\n")

    print(f"Wrote {len(metrics_rows)} threshold rows and {len(cost_rows)} cost rows to {out_dir}")


if __name__ == "__main__":
    main()
