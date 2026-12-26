"""Export ColdGuard analysis results to external health-information systems."""

from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from typing import Any, Dict, Optional


def to_dhis2_payload(
    result: Dict[str, Any],
    org_unit: str,
    period: Optional[str] = None,
) -> Dict[str, Any]:
    """Convert a :func:`core.utils.run_analysis` result into a DHIS2 ``dataValues`` payload.

    Parameters
    ----------
    result : dict
        Output of ``run_analysis``.
    org_unit : str
        DHIS2 organisation-unit UID of the reporting facility.
    period : str, optional
        DHIS2 daily period (``YYYYMMDD``). Defaults to today (UTC).

    Returns
    -------
    dict
        ``{"dataValues": [...]}`` ready to POST to ``/api/dataValueSets``.
        Data-element codes: CG_DECISION, CG_POTENCY_MEAN, CG_CI90_LOWER,
        CG_CI90_UPPER, CG_VACCINE_TYPE, CG_AUDIT_HASH.
    """
    if not org_unit or not org_unit.strip():
        raise ValueError("org_unit is required")
    if period is None:
        period = datetime.now(timezone.utc).strftime("%Y%m%d")
    if len(period) != 8 or not (period.isascii() and period.isdigit()):
        raise ValueError("period must be in YYYYMMDD format")
    try:
        datetime.strptime(period, "%Y%m%d")
    except ValueError:
        raise ValueError("period must be a real calendar date in YYYYMMDD format") from None

    dec = result["decision_output"]
    values = {
        "CG_DECISION": dec.decision.value,
        "CG_POTENCY_MEAN": f"{dec.estimated_potency_pct:.1f}",
        "CG_CI90_LOWER": f"{dec.ci_90[0]:.1f}",
        "CG_CI90_UPPER": f"{dec.ci_90[1]:.1f}",
        "CG_VACCINE_TYPE": result["vaccine_type"],
        "CG_AUDIT_HASH": dec.audit_hash,
    }
    return {
        "dataValues": [
            {"dataElement": de, "value": v, "period": period, "orgUnit": org_unit}
            for de, v in values.items()
        ]
    }


def to_fhir_observation(
    result: Dict[str, Any],
    immunization_reference: Optional[str] = None,
    effective_timestamp: Optional[float] = None,
) -> Dict[str, Any]:
    """Convert a ColdGuard analysis result into a FHIR R4 Observation.

    The optional immunization reference is copied unchanged into ``focus``.
    The optional Unix timestamp is converted to an ISO-8601 UTC timestamp.

    No patient or facility resources or identifiers are created.
    """
    if immunization_reference is not None:
        if not re.fullmatch(
            r"Immunization/[A-Za-z0-9\-.]{1,64}",
            immunization_reference,
        ):
            raise ValueError(
                "immunization_reference must match "
                "Immunization/{id} with a 1-64 character ID "
                "containing only letters, digits, hyphens, or periods"
            )

    effective_datetime = None
    if effective_timestamp is not None:
        if not math.isfinite(effective_timestamp):
            raise ValueError("effective_timestamp must be finite")
        try:
            effective_datetime = (
                datetime.fromtimestamp(effective_timestamp, timezone.utc)
                .isoformat()
                .replace("+00:00", "Z")
            )
        except (OverflowError, OSError, ValueError):
            raise ValueError(
                "effective_timestamp is outside the supported range"
            ) from None

    decision_output = result["decision_output"]
    decision = decision_output.decision.value

    observation = {
        "resourceType": "Observation",
        "status": "final",
        "identifier": [
            {
                "system": "urn:coldguard:audit-hash",
                "value": decision_output.audit_hash,
            }
        ],
        "code": {
            "coding": [
                {
                    "system": "urn:coldguard:observation-code",
                    "code": "vaccine-potency-assessment",
                    "display": "Vaccine potency assessment",
                }
            ]
        },
        "valueQuantity": {
            "value": decision_output.estimated_potency_pct,
            "unit": "%",
            "system": "http://unitsofmeasure.org",
            "code": "%",
        },
        "component": [
            {
                "code": {
                    "coding": [
                        {
                            "system": "urn:coldguard:observation-component",
                            "code": "ci-90-lower",
                            "display": "90% confidence interval lower bound",
                        }
                    ]
                },
                "valueQuantity": {
                    "value": decision_output.ci_90[0],
                    "unit": "%",
                    "system": "http://unitsofmeasure.org",
                    "code": "%",
                },
            },
            {
                "code": {
                    "coding": [
                        {
                            "system": "urn:coldguard:observation-component",
                            "code": "ci-90-upper",
                            "display": "90% confidence interval upper bound",
                        }
                    ]
                },
                "valueQuantity": {
                    "value": decision_output.ci_90[1],
                    "unit": "%",
                    "system": "http://unitsofmeasure.org",
                    "code": "%",
                },
            },
            {
                "code": {
                    "coding": [
                        {
                            "system": "urn:coldguard:observation-component",
                            "code": "coldguard-decision",
                            "display": "ColdGuard decision",
                        }
                    ]
                },
                "valueCodeableConcept": {
                    "coding": [
                        {
                            "system": "urn:coldguard:decision",
                            "code": decision,
                            "display": decision,
                        }
                    ],
                    "text": decision,
                },
            },
        ],
    }

    if effective_datetime is not None:
        observation["effectiveDateTime"] = effective_datetime

    if immunization_reference is not None:
        observation["focus"] = [{"reference": immunization_reference}]

    return observation
