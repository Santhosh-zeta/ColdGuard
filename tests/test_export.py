import numpy as np
import pytest

from core.export import to_dhis2_payload, to_fhir_observation
from core.utils import run_analysis


@pytest.fixture(scope="module")
def result():
    ts = np.arange(0, 24 * 3600, 3600, dtype=float)
    return run_analysis("DPT", ts, np.full(24, 5.0), n_mc_samples=200)


def test_payload_shape(result):
    p = to_dhis2_payload(result, "FAC123", "20260115")
    vals = {v["dataElement"]: v for v in p["dataValues"]}
    assert set(vals) == {"CG_DECISION", "CG_POTENCY_MEAN", "CG_CI90_LOWER",
                         "CG_CI90_UPPER", "CG_VACCINE_TYPE", "CG_AUDIT_HASH"}
    assert all(v["orgUnit"] == "FAC123" and v["period"] == "20260115" for v in vals.values())
    assert vals["CG_VACCINE_TYPE"]["value"] == "DPT"
    assert vals["CG_DECISION"]["value"] in {"USE", "INVESTIGATE", "DISCARD"}


def test_default_period_is_today(result):
    p = to_dhis2_payload(result, "FAC123")
    assert len(p["dataValues"][0]["period"]) == 8


@pytest.mark.parametrize("org,period", [("", "20260115"), ("  ", None), ("F", "2026-01-15")])
def test_invalid_inputs(result, org, period):
    with pytest.raises(ValueError):
        to_dhis2_payload(result, org, period)



def test_fhir_observation_shape(result):
    observation = to_fhir_observation(
        result,
        immunization_reference="Immunization/123",
        effective_timestamp=1694599200,
    )

    decision = result["decision_output"]

    assert observation["resourceType"] == "Observation"
    assert observation["status"] == "final"
    assert observation["effectiveDateTime"].endswith("Z")
    assert observation["focus"] == [
        {"reference": "Immunization/123"}
    ]

    assert observation["valueQuantity"]["value"] == pytest.approx(
        decision.estimated_potency_pct
    )
    assert observation["valueQuantity"]["code"] == "%"

    assert len(observation["component"]) == 3

    assert observation["component"][0]["valueQuantity"]["value"] == pytest.approx(
        decision.ci_90[0]
    )
    assert observation["component"][1]["valueQuantity"]["value"] == pytest.approx(
        decision.ci_90[1]
    )
    assert observation["component"][2]["valueCodeableConcept"]["coding"][0]["code"] == (
        decision.decision.value
    )

    assert observation["identifier"][0]["value"] == decision.audit_hash


def test_fhir_observation_without_optional_fields(result):
    observation = to_fhir_observation(result)

    assert "focus" not in observation
    assert "effectiveDateTime" not in observation


def test_fhir_reference_is_preserved_unchanged(result):
    reference = "Immunization/abc-123.X"

    observation = to_fhir_observation(
        result,
        immunization_reference=reference,
    )

    assert observation["focus"][0]["reference"] == reference


@pytest.mark.parametrize(
    "reference",
    [
        "",
        "   ",
        "Patient/123",
        "Immunization/",
        "Immunization/" + "a" * 65,
        "Immunization/abc def",
        "Immunization/abc/123",
        "Immunization/abc_123",
        " Immunization/123",
        "Immunization/123 ",
    ],
)
def test_fhir_rejects_invalid_reference(result, reference):
    with pytest.raises(ValueError, match="immunization_reference"):
        to_fhir_observation(
            result,
            immunization_reference=reference,
        )


@pytest.mark.parametrize(
    "timestamp",
    [float("nan"), float("inf"), float("-inf")],
)
def test_fhir_rejects_non_finite_timestamp(result, timestamp):
    with pytest.raises(ValueError, match="must be finite"):
        to_fhir_observation(
            result,
            effective_timestamp=timestamp,
        )


def test_fhir_observation_validates_against_r4_model(result):
    Observation = pytest.importorskip(
        "fhir.resources.observation"
    ).Observation

    observation = to_fhir_observation(
        result,
        immunization_reference="Immunization/123",
        effective_timestamp=1694599200,
    )

    validated = Observation(**observation)

    assert validated.resource_type == "Observation"
    assert validated.status == "final"
    assert validated.focus[0].reference == "Immunization/123"
