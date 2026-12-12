"""Global sensitivity analysis (Sobol first- and total-order indices) for ColdGuard.

Uses quasi-Monte Carlo Sobol sequences (Saltelli / Jansen estimators) via SciPy
to quantify how much variance in predicted vaccine potency is driven by each
uncertain model input:
  - Ea: activation energy (J/mol)
  - ln_A: log pre-exponential factor (ln hr^-1)
  - logger_noise: temperature sensor offset (°C)
  - freeze_retention: freeze-damage retention factor when sub-zero events occur
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, List, Optional

import numpy as np
from scipy.stats import norm, qmc

from .arrhenius import compute_freeze_damage_fraction
from .vaccine_params import FREEZE_THRESHOLD_C, R_GAS, VaccineParams

PARAMETER_NAMES = ("Ea", "ln_A", "logger_noise", "freeze_retention")


@dataclass(frozen=True)
class SobolParameterResult:
    parameter: str
    first_order: float
    total_order: float
    rank: int


def _evaluate_potency_batch(
    ts: np.ndarray,
    tc: np.ndarray,
    params: VaccineParams,
    u_matrix: np.ndarray,
    logger_accuracy_C: float,
    initial_potency: float,
) -> np.ndarray:
    """Evaluate potency for a batch of unit-hypercube samples ``u_matrix`` (N, 4)."""
    clipped = np.clip(u_matrix, 1e-6, 1.0 - 1e-6)
    z = norm.ppf(clipped[:, :3])

    Ea = params.Ea_mean + params.Ea_std * z[:, 0]
    ln_A = math.log(params.A) + params.A_log_std * z[:, 1]
    dT = logger_accuracy_C * z[:, 2]

    has_freeze = params.freeze_sensitive and bool(np.any(tc < FREEZE_THRESHOLD_C))
    if has_freeze:
        # Explore plausible freeze-retention uncertainty around the baseline model
        base_freeze = compute_freeze_damage_fraction(ts, tc, params)
        low = max(0.01, base_freeze * 0.5)
        high = min(1.0, base_freeze * 1.5)
        freeze_factor = low + clipped[:, 3] * (high - low)
    else:
        freeze_factor = np.ones(len(u_matrix), dtype=float)

    dt_hours = np.diff(ts) / 3600.0
    T_K = (tc[np.newaxis, :] + dT[:, np.newaxis]) + 273.15
    k = np.exp(ln_A[:, np.newaxis] - Ea[:, np.newaxis] / (R_GAS * T_K))
    D = np.sum(0.5 * (k[:, :-1] + k[:, 1:]) * dt_hours, axis=1)
    potencies = initial_potency * np.exp(-D) * freeze_factor
    return np.clip(potencies, 0.0, 1.0)


def compute_sobol_indices(
    timestamps: np.ndarray,
    temperatures_C: np.ndarray,
    vaccine_params: VaccineParams,
    n_base: int = 512,
    logger_accuracy_C: float = 0.5,
    initial_potency: float = 1.0,
    seed: Optional[int] = 42,
) -> List[SobolParameterResult]:
    """Compute Sobol first-order (S_i) and total-order (S_Ti) indices.

    Parameters
    ----------
    timestamps : array-like
        Unix timestamps in seconds.
    temperatures_C : array-like
        Temperature readings in °C.
    vaccine_params : VaccineParams
        Vaccine kinetic parameters and uncertainties.
    n_base : int, default 512
        Base Sobol sample count (should be a power of 2; total evaluations = (d + 2) * n_base).
    logger_accuracy_C : float, default 0.5
        1-sigma sensor accuracy in °C.
    initial_potency : float, default 1.0
        Initial potency fraction in [0, 1].
    seed : int, optional
        Seed for deterministic scrambled Sobol sequence.

    Returns
    -------
    list of SobolParameterResult
        Ranked descending by total-order Sobol index ``total_order``.
    """
    ts = np.asarray(timestamps, dtype=float)
    tc = np.asarray(temperatures_C, dtype=float)
    d = len(PARAMETER_NAMES)

    # Round n_base to next power of 2 if needed for balanced Sobol net properties
    m = max(4, int(math.ceil(math.log2(max(n_base, 16)))))
    n = 2**m

    sampler = qmc.Sobol(d=2 * d, scramble=True, seed=seed)
    ab = sampler.random_base2(m=m)
    A = ab[:, :d]
    B = ab[:, d:]

    y_A = _evaluate_potency_batch(ts, tc, vaccine_params, A, logger_accuracy_C, initial_potency)
    y_B = _evaluate_potency_batch(ts, tc, vaccine_params, B, logger_accuracy_C, initial_potency)

    total_var = float(np.var(np.concatenate([y_A, y_B]), ddof=1))

    raw_results = []
    for idx, name in enumerate(PARAMETER_NAMES):
        AB_i = A.copy()
        AB_i[:, idx] = B[:, idx]
        y_AB_i = _evaluate_potency_batch(
            ts, tc, vaccine_params, AB_i, logger_accuracy_C, initial_potency
        )

        if total_var <= 1e-18:
            s_i = 0.0
            s_ti = 0.0
        else:
            # Saltelli (2010) first-order & Jansen (1999) total-order estimators
            s_i = float(np.mean(y_B * (y_AB_i - y_A)) / total_var)
            s_ti = float(0.5 * np.mean((y_A - y_AB_i) ** 2) / total_var)
            s_i = float(np.clip(s_i, 0.0, 1.0))
            s_ti = float(np.clip(s_ti, 0.0, 1.0))

        raw_results.append((name, s_i, s_ti))

    raw_results.sort(key=lambda item: item[2], reverse=True)
    return [
        SobolParameterResult(
            parameter=name,
            first_order=s_i,
            total_order=s_ti,
            rank=rank_idx + 1,
        )
        for rank_idx, (name, s_i, s_ti) in enumerate(raw_results)
    ]


def summarize_scenario_sensitivities(
    scenario_paths: Iterable[tuple[str, str]],
    vaccine_params: VaccineParams,
    n_base: int = 512,
    seed: int = 42,
) -> dict[str, List[SobolParameterResult]]:
    """Compute ranked Sobol indices across multiple CSV scenario files."""
    from .utils import parse_csv_log

    summary: dict[str, List[SobolParameterResult]] = {}
    for label, path in scenario_paths:
        ts, tc = parse_csv_log(path)
        summary[label] = compute_sobol_indices(
            ts, tc, vaccine_params, n_base=n_base, seed=seed
        )
    return summary
