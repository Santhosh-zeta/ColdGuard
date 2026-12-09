"""The Python vaccine table, the JSON table and the mobile engine must agree."""
import json
import re
from pathlib import Path

import pytest

from core.vaccine_params import VACCINE_DB

ROOT = Path(__file__).resolve().parent.parent
JSON_DB = json.loads((ROOT / "data/parameters/vaccine_arrhenius_db.json").read_text())["vaccines"]
JS_SRC = (ROOT / "mobile_app/src/engine/arrhenius.js").read_text()


def test_json_covers_every_vaccine():
    assert set(JSON_DB) == set(VACCINE_DB)


@pytest.mark.parametrize("key", sorted(VACCINE_DB))
def test_json_matches_python(key):
    py, js = VACCINE_DB[key], JSON_DB[key]
    for field in ("Ea_mean", "Ea_std", "A_log_std", "shelf_life_hours", "ref_temp_K",
                  "min_potency_threshold", "freeze_sensitive"):
        assert js[field] == getattr(py, field), field
    assert js["A"] == pytest.approx(py.A, rel=1e-9)


@pytest.mark.parametrize("key", sorted(VACCINE_DB))
def test_mobile_engine_matches_python(key):
    block = re.search(rf"\n  {key}: \{{(.*?)\n  \}},", JS_SRC, re.S)
    assert block, f"{key} missing from arrhenius.js"
    text = block.group(1)

    def num(name):
        return float(re.search(rf"{name}: ([0-9.eE+-]+)", text).group(1))

    py = VACCINE_DB[key]
    assert num("Ea_mean") == py.Ea_mean
    assert num("Ea_std") == py.Ea_std
    assert num("A_log_std") == py.A_log_std
    assert num("shelf_life_hours") == py.shelf_life_hours
    assert num("ref_temp_K") == py.ref_temp_K
    assert num("min_potency_threshold") == py.min_potency_threshold
    assert num("A") == pytest.approx(py.A, rel=1e-3)
    assert ("freeze_sensitive: true" in text) == py.freeze_sensitive
