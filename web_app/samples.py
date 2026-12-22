"""
Sample temperature logs shipped in ``data/raw/``, with plain-language labels.

These let a first-time visitor see a real result in one click, and give
trainers a set of realistic cold-chain situations to walk through.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Dict, List

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SAMPLE_DIR = os.path.join(_REPO_ROOT, "data", "raw")


@dataclass(frozen=True)
class SampleLog:
    filename: str
    title: str
    description: str
    vaccine: str  # suggested vaccine key in VACCINE_DB

    @property
    def path(self) -> str:
        return os.path.join(SAMPLE_DIR, self.filename)


SAMPLES: List[SampleLog] = [
    SampleLog(
        "demo_dpt_power_outage.csv",
        "Power outage (DPT, 10 h at 14 °C)",
        "A clinic fridge loses power for about ten hours and warms to 14 °C, then recovers.",
        "DPT",
    ),
    SampleLog(
        "normal_cold_storage.csv",
        "Normal storage (7 days at 4 °C)",
        "A well-run fridge holding 4 °C for a week. What a good log looks like.",
        "DPT",
    ),
    SampleLog(
        "brief_excursion_15c.csv",
        "Brief excursion (4 h at 15 °C)",
        "The fridge door is left open; the log rises to 15 °C for four hours.",
        "DPT",
    ),
    SampleLog(
        "extended_excursion_25c.csv",
        "Extended excursion (24 h at 25 °C)",
        "A full day at room temperature during a breakdown.",
        "MMR",
    ),
    SampleLog(
        "multiple_excursions.csv",
        "Repeated excursions (12-18 °C)",
        "Three separate warm periods over a week of storage.",
        "DPT",
    ),
    SampleLog(
        "transport_scenario.csv",
        "Transport (peak 22 °C)",
        "A cold box warms to 22 °C over four hours in transit, then cools back down.",
        "OPV",
    ),
    SampleLog(
        "outreach_scenario.csv",
        "Outreach session (3 h at 35 °C)",
        "Vials left in the sun during an outreach session.",
        "OPV",
    ),
    SampleLog(
        "near_freeze.csv",
        "Near freezing (0.5 °C)",
        "The fridge dips close to freezing for three hours, without going below 0 °C.",
        "HepB",
    ),
    SampleLog(
        "freeze_event.csv",
        "Freeze event (-5 °C for 2 h)",
        "A freeze-sensitive vaccine goes below 0 °C, which can destroy it.",
        "DPT",
    ),
    SampleLog(
        "logging_gap.csv",
        "Logging gap (7 h missing)",
        "The logger stops recording for several hours. Shows the data-quality checks.",
        "DPT",
    ),
    SampleLog(
        "worst_case.csv",
        "Worst case (48 h at 20 °C)",
        "Two days at 20 °C, tried here with heat-sensitive oral polio vaccine.",
        "OPV",
    ),
    SampleLog(
        "je_normal_storage.csv",
        "JE vaccine, normal storage",
        "Japanese Encephalitis vaccine held at 5 °C, read every 6 hours.",
        "JE",
    ),
    SampleLog(
        "mena_normal_storage.csv",
        "MenA vaccine, normal storage",
        "Meningitis A conjugate vaccine held at 5 °C, read every 6 hours.",
        "MenA",
    ),
    SampleLog(
        "typhoid_normal_storage.csv",
        "Typhoid vaccine, normal storage",
        "Typhoid Vi vaccine held at 5 °C, read every 6 hours.",
        "Typhoid",
    ),
    SampleLog(
        "yf_normal_storage.csv",
        "Yellow fever vaccine, normal storage",
        "Yellow fever vaccine held at 5 °C, read every 6 hours.",
        "YF",
    ),
]


def available_samples() -> Dict[str, SampleLog]:
    """Samples whose file exists, keyed by filename, in display order."""
    return {s.filename: s for s in SAMPLES if os.path.isfile(s.path)}
