"""Hosted ColdGuard web app for Vercel.

A small, public, read-only front door to the engine: one bounded analysis
endpoint, the vaccine list, the sample logs and the static site in ``site/``.
The full REST API (``api/main.py``: batch, jobs, DHIS2) is not exposed here,
because it has no authentication and allows very large requests (#76).

Nothing about the uploaded log is stored or logged. Signed-in users can save
the analysis *summary* to their own history in Supabase from the browser
(see docs/DATABASE.md); the server never sees their session.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from api.main import AnalysisResponse
from core import __version__
from core.utils import parse_csv_text, parse_timezone, run_analysis
from core.vaccine_params import VACCINE_DB

ROOT = Path(__file__).parent
SITE = ROOT / "site"
SAMPLES = ROOT / "data" / "raw"

MAX_CSV_CHARS = 1_000_000  # about 30k readings
MAX_READINGS = 20_000
N_SAMPLES = 2_000

logger = logging.getLogger("coldguard.web")

app = FastAPI(
    title="ColdGuard",
    version=__version__,
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)


class WebAnalysisRequest(BaseModel):
    vaccine: str = Field(..., max_length=64)
    csv_data: str = Field(..., max_length=MAX_CSV_CHARS)
    tz: str = Field("Asia/Kolkata", max_length=64)

    @field_validator("tz")
    @classmethod
    def _tz(cls, v: str) -> str:
        parse_timezone(v)
        return v


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/vaccines")
def vaccines() -> dict:
    items = [
        {
            "key": key,
            "name": p.name,
            "freeze_sensitive": bool(p.freeze_sensitive),
            "min_potency_pct": round(100 * float(p.min_potency_threshold)),
        }
        for key, p in VACCINE_DB.items()
    ]
    return {"vaccines": items}


@app.get("/api/config")
def config() -> dict:
    """Public browser config. Only the Supabase URL and *publishable* key."""
    url = os.environ.get("SUPABASE_URL", "")
    key = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "")
    return {
        "supabase": {
            "url": url,
            "publishableKey": key,
            "schema": os.environ.get("SUPABASE_SCHEMA", "coldguard"),
        }
        if url and key
        else None,
        "version": __version__,
    }


@app.post("/api/analyse")
def analyse(req: WebAnalysisRequest) -> dict:
    if req.vaccine not in VACCINE_DB:
        raise HTTPException(422, f"Unknown vaccine. Choose one of: {', '.join(VACCINE_DB)}")
    try:
        ts, temps = parse_csv_text(req.csv_data, tz=req.tz)
        if len(ts) < 2:
            raise ValueError("The log needs at least 2 readings.")
        if len(ts) > MAX_READINGS:
            raise ValueError(f"The hosted app takes up to {MAX_READINGS:,} readings per log.")
        if (temps < -30).any() or (temps > 60).any():
            raise ValueError("Temperatures must be between -30 °C and 60 °C.")
        result = run_analysis(
            vaccine_type=req.vaccine,
            timestamps=ts,
            temperatures_C=temps,
            n_mc_samples=N_SAMPLES,
        )
    except ValueError as e:
        raise HTTPException(422, str(e))
    except Exception as e:  # never echo log contents
        logger.error("web analysis failed: %s", type(e).__name__)
        raise HTTPException(500, "The analysis failed. Please check the file and try again.")
    out = AnalysisResponse.from_analysis(result).model_dump(by_alias=True)
    out["n_readings"] = int(len(ts))
    out["log_start"] = float(ts[0])
    out["log_end"] = float(ts[-1])
    out["min_potency_pct"] = round(100 * float(VACCINE_DB[req.vaccine].min_potency_threshold))
    out["engine_version"] = __version__
    # JavaScript numbers lose precision above 2**53; send the seed as text too.
    out["seed_str"] = None if out.get("seed") is None else str(out["seed"])
    return out


@app.get("/auth/callback")
def auth_callback() -> FileResponse:
    # Supabase sign-in links land here; the page finishes the sign-in in the browser.
    return FileResponse(SITE / "index.html")


app.mount("/samples", StaticFiles(directory=SAMPLES), name="samples")
app.mount("/", StaticFiles(directory=SITE, html=True), name="site")
