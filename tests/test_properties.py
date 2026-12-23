import numpy as np
from hypothesis import given, settings, strategies as st

from core.arrhenius import (
    arrhenius_k,
    compute_mkt,
    compute_potency,
    compute_freeze_damage_fraction,
    integrate_degradation,
)
from core.bayesian import monte_carlo_potency_distribution
from core.vaccine_params import VACCINE_DB


finite_temperatures = st.floats(
    min_value=-40.0,
    max_value=80.0,
    allow_nan=False,
    allow_infinity=False,
)

positive_deltas = st.floats(
    min_value=0.1,
    max_value=10.0,
    allow_nan=False,
    allow_infinity=False,
)

activation_energies = st.floats(
    min_value=10_000.0,
    max_value=150_000.0,
    allow_nan=False,
    allow_infinity=False,
)

pre_exponential_factors = st.floats(
    min_value=1e-3,
    max_value=1e12,
    allow_nan=False,
    allow_infinity=False,
)


@settings(max_examples=40)
@given(
    temperature=finite_temperatures,
    increase=positive_deltas,
    ea=activation_energies,
    factor=pre_exponential_factors,
)
def test_arrhenius_rate_increases_with_temperature(temperature, increase, ea, factor):
    cold_rate = arrhenius_k(temperature + 273.15, ea, factor)
    warm_rate = arrhenius_k(temperature + increase + 273.15, ea, factor)

    assert warm_rate > cold_rate


@settings(max_examples=40)
@given(
    temperatures=st.lists(finite_temperatures, min_size=2, max_size=8),
    increase=positive_deltas,
    ea=activation_energies,
    factor=pre_exponential_factors,
)
def test_degradation_does_not_decrease_when_temperatures_increase(
    temperatures, increase, ea, factor
):
    timestamps = np.arange(len(temperatures), dtype=float) * 3600
    cold_temperatures = np.array(temperatures)
    warm_temperatures = cold_temperatures + increase

    cold_damage = integrate_degradation(timestamps, cold_temperatures, ea, factor)
    warm_damage = integrate_degradation(timestamps, warm_temperatures, ea, factor)

    assert warm_damage >= cold_damage


@settings(max_examples=40)
@given(
    temperatures=st.lists(finite_temperatures, min_size=2, max_size=8),
    increase=positive_deltas,
    ea=activation_energies,
    factor=pre_exponential_factors,
)
def test_potency_does_not_increase_when_temperatures_increase(temperatures, increase, ea, factor):
    timestamps = np.arange(len(temperatures), dtype=float) * 3600
    cold_temperatures = np.array(temperatures)
    warm_temperatures = cold_temperatures + increase

    cold_potency = compute_potency(timestamps, cold_temperatures, ea, factor)
    warm_potency = compute_potency(timestamps, warm_temperatures, ea, factor)

    assert warm_potency <= cold_potency


@settings(max_examples=40)
@given(temperatures=st.lists(finite_temperatures, min_size=2, max_size=8))
def test_mkt_stays_within_temperature_range(temperatures):
    mkt = compute_mkt(np.array(temperatures))

    assert min(temperatures) - 1e-9 <= mkt <= max(temperatures) + 1e-9


@settings(max_examples=20)
@given(
    temperatures=st.lists(
        st.floats(
            min_value=2.0,
            max_value=25.0,
            allow_nan=False,
            allow_infinity=False,
        ),
        min_size=2,
        max_size=6,
    ),
    increase=positive_deltas,
)
def test_monte_carlo_potency_does_not_increase_under_warmer_exposure(temperatures, increase):
    timestamps = np.arange(len(temperatures), dtype=float) * 3600
    vaccine = VACCINE_DB["OPV"]

    cold_samples = monte_carlo_potency_distribution(
        timestamps,
        np.array(temperatures),
        vaccine,
        n_samples=32,
        rng=np.random.default_rng(42),
    )

    warm_samples = monte_carlo_potency_distribution(
        timestamps,
        np.array(temperatures) + increase,
        vaccine,
        n_samples=32,
        rng=np.random.default_rng(42),
    )

    assert np.all(warm_samples <= cold_samples + 1e-12)


@settings(max_examples=30)
@given(
    freeze_hours=st.floats(
        min_value=0.1,
        max_value=48.0,
        allow_nan=False,
        allow_infinity=False,
    ),
    extra_hours=st.floats(
        min_value=0.1,
        max_value=48.0,
        allow_nan=False,
        allow_infinity=False,
    ),
)
def test_freeze_retention_does_not_increase_with_longer_freeze_exposure(freeze_hours, extra_hours):
    vaccine = VACCINE_DB["DPT"]

    short_timestamps = np.array([0.0, freeze_hours * 3600])
    long_timestamps = np.array([0.0, (freeze_hours + extra_hours) * 3600])
    temperatures = np.array([-5.0, -5.0])

    short_retention = compute_freeze_damage_fraction(short_timestamps, temperatures, vaccine)
    long_retention = compute_freeze_damage_fraction(long_timestamps, temperatures, vaccine)

    assert long_retention <= short_retention


@settings(max_examples=30)
@given(
    duration=st.floats(
        min_value=0.1,
        max_value=48.0,
        allow_nan=False,
        allow_infinity=False,
    )
)
def test_non_freeze_sensitive_vaccine_has_no_freeze_damage(duration):
    vaccine = VACCINE_DB["OPV"]
    timestamps = np.array([0.0, duration * 3600])
    temperatures = np.array([-10.0, -10.0])

    retention = compute_freeze_damage_fraction(timestamps, temperatures, vaccine)

    assert retention == 1.0
