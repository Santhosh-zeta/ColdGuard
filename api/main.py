"""
ColdGuard FastAPI REST wrapper for the Bayesian vaccine potency engine.

Expose the Python scientific engine as a self-hosted REST API.

Usage:
    pip install fastapi uvicorn pydantic
    python -m uvicorn api.main:app --reload --port 8000
"""

import logging
import os
import sys
import uuid
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# Allow importing from repo root
sys.path.insert(0, str(Path(__file__).parent.parent))

from api.jobs import JobManager, JobQueueFullError
from core import __version__
from core.export import to_dhis2_payload, to_fhir_observation
from core.utils import parse_csv_text, parse_timezone, run_analysis
from core.vaccine_params import VACCINE_DB

logger = logging.getLogger("coldguard.api")

# Upper bounds that keep a single request from exhausting memory or CPU.
MAX_READINGS = 100_000
MAX_CSV_CHARS = 5_000_000

app = FastAPI(
    title="ColdGuard API",
    description="Kinetic-Bayesian vaccine potency estimator",
    version=__version__,
)


# Request/Response models
class AnalysisRequest(BaseModel):
    """Request model for POST /analyse endpoint."""
    vaccine: str = Field(..., max_length=64, json_schema_extra={"example": "DPT"})
    timestamps: List[float] = Field(
        ...,
        max_length=MAX_READINGS,
        description="Unix timestamps (seconds since epoch) for each temperature reading",
        json_schema_extra={"example": [1694592000, 1694595600, 1694599200]}
    )
    temperatures_c: List[float] = Field(
        ...,
        max_length=MAX_READINGS,
        description="Temperature readings in Celsius, must match timestamps length",
        json_schema_extra={"example": [5.2, 6.1, 4.8]}
    )
    n_mc_samples: int = Field(1000, ge=100, le=100000, description="Monte Carlo sample count")
    initial_potency: float = Field(1.0, ge=0, le=1.0, description="Initial potency fraction (0-1)")
    logger_accuracy_c: float = Field(0.5, ge=0.1, le=2.0, description="Temperature sensor uncertainty in °C")
    seed: Optional[int] = Field(None, ge=0, description="RNG seed for reproducible results")

    @field_validator('vaccine')
    @classmethod
    def validate_vaccine(cls, v):
        if v not in VACCINE_DB:
            raise ValueError(f"Unknown vaccine. Must be one of: {', '.join(VACCINE_DB.keys())}")
        return v

    @field_validator('temperatures_c')
    @classmethod
    def validate_temps(cls, v):
        if len(v) < 2:
            raise ValueError("At least 2 temperature readings required")
        if any(t < -30 or t > 60 for t in v):
            raise ValueError("Temperature must be between -30°C and 60°C")
        return v

    @field_validator('timestamps')
    @classmethod
    def validate_timestamps(cls, v):
        if len(v) < 2:
            raise ValueError("At least 2 timestamps required")
        if any(b <= a for a, b in zip(v, v[1:])):
            raise ValueError("timestamps must be strictly increasing")
        return v

    @model_validator(mode='after')
    def validate_match(self):
        if len(self.timestamps) != len(self.temperatures_c):
            raise ValueError("timestamps and temperatures_c must have matching lengths")
        return self


class DecisionOutput(BaseModel):
    """Decision output model."""
    decision: str = Field(..., description="USE | INVESTIGATE | DISCARD")
    estimated_potency_pct: float = Field(..., description="Estimated potency as percentage")
    ci_90: tuple = Field(..., description="90% confidence interval as [lower, upper]")
    confidence: float = Field(..., description="Confidence value (0-1)")
    explanation: str = Field(..., description="Natural language explanation")
    audit_hash: str = Field(..., description="Audit trail hash")


class AnalysisResponse(BaseModel):
    """Response model for POST /analyse endpoint."""
    vaccine: str
    vaccine_name: str
    decision_output: DecisionOutput
    potency_mean_pct: float
    mkt_c: float = Field(..., alias="mkt_C", description="Mean Kinetic Temperature in Celsius")
    model_config = ConfigDict(populate_by_name=True)
    point_estimate_potency: float
    seed: Optional[int] = None
    freeze_events: List[dict]
    data_quality_warnings: List[str]
    logging_gaps: List[dict]
    segment_attribution: List[dict]

    @staticmethod
    def from_analysis(result: dict) -> "AnalysisResponse":
        """Convert core.utils.run_analysis output to response model."""
        dec_out = result["decision_output"]
        return AnalysisResponse(
            vaccine=result["vaccine_type"],
            vaccine_name=result["vaccine_name"],
            decision_output=DecisionOutput(
                decision=dec_out.decision.value,
                estimated_potency_pct=dec_out.estimated_potency_pct,
                ci_90=dec_out.ci_90,
                confidence=float(dec_out.confidence),
                explanation=dec_out.natural_language_explanation,
                audit_hash=dec_out.audit_hash,
            ),
            potency_mean_pct=dec_out.estimated_potency_pct,
            mkt_C=result["mkt_C"],
            point_estimate_potency=result["point_estimate_potency"],
            seed=result.get("seed"),
            freeze_events=result["freeze_events"],
            data_quality_warnings=result["data_quality_warnings"],
            logging_gaps=result["logging_gaps"],
            segment_attribution=result["segment_attribution"],
        )


class VaccineInfo(BaseModel):
    """Vaccine metadata model."""
    key: str = Field(..., json_schema_extra={"example": "DPT"})
    name: str = Field(..., json_schema_extra={"example": "DPT (Diphtheria-Pertussis-Tetanus)"})
    freeze_sensitive: bool = Field(..., json_schema_extra={"example": True})

class VaccineDetail(BaseModel):
    """Full kinetic parameters and metadata for one vaccine."""

    key: str = Field(..., json_schema_extra={"example": "DPT"})
    name: str = Field(..., json_schema_extra={"example": "DPT (Diphtheria-Pertussis-Tetanus)"})
    Ea_mean: float = Field(..., description="Mean activation energy (J/mol)")
    Ea_std: float = Field(..., description="Standard deviation of Ea (J/mol)")
    A: float = Field(..., description="Pre-exponential factor A (1/hr)")
    A_log_std: float = Field(..., description="Standard deviation of log(A)")
    shelf_life_hours: float = Field(..., description="hours at ref_temp_K to min_potency_threshold")
    ref_temp_K: float = Field(..., description="Reference storage temperature (K)")
    min_potency_threshold: float = Field(
        ..., description="Minimum acceptable potency as a fraction of initial potency"
    )
    freeze_sensitive: bool = Field(..., description="True if freezing damages the vaccine")

class VaccinesResponse(BaseModel):
    """Response model for GET /vaccines endpoint."""
    vaccines: List[VaccineInfo]
    count: int


class HealthResponse(BaseModel):
    """Response model for GET /health endpoint."""
    status: str = "ok"
    version: str = __version__


# Endpoints

@app.post("/analyse", response_model=AnalysisResponse, tags=["analysis"])
def analyse(request: AnalysisRequest):
    """
    Analyze vaccine potency from temperature log.

    Takes a temperature log and vaccine type, returns estimated potency,
    decision (USE/INVESTIGATE/DISCARD), confidence, and explanations.
    """
    try:
        result = run_analysis(
            vaccine_type=request.vaccine,
            timestamps=request.timestamps,
            temperatures_C=request.temperatures_c,
            initial_potency=request.initial_potency,
            n_mc_samples=request.n_mc_samples,
            logger_accuracy_C=request.logger_accuracy_c,
            seed=request.seed,
        )
        return AnalysisResponse.from_analysis(result)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=f"Invalid analysis request: {str(e)}")
    except Exception as e:
        # Log the exception type only: its message or traceback can carry
        # temperature-log or facility data, which must never reach logs.
        logger.error("analysis failed: %s", type(e).__name__)
        raise HTTPException(status_code=400, detail="Analysis failed: internal error")


class BatchItem(BaseModel):
    """One vaccine lot in a batch request."""
    vaccine: str = Field(..., max_length=64, json_schema_extra={"example": "DPT"})
    csv_data: str = Field(
        ...,
        max_length=MAX_CSV_CHARS,
        description="CSV text with a timestamp column and a temperature column",
    )
    initial_potency: float = Field(1.0, ge=0, le=1.0)
    label: Optional[str] = Field(
        None, max_length=200, description="Optional lot / facility label echoed back"
    )


class BatchRequest(BaseModel):
    """Request model for POST /batch-analyse."""
    batch: List[BatchItem] = Field(..., min_length=1, max_length=100)
    n_mc_samples: int = Field(1000, ge=100, le=100000)
    logger_accuracy_c: float = Field(0.5, ge=0.1, le=2.0)
    tz: str = Field(
        "Asia/Kolkata",
        max_length=64,
        description="IANA timezone used to interpret naive CSV timestamps",
    )

    @field_validator("tz")
    @classmethod
    def validate_tz(cls, v):
        parse_timezone(v)
        return v


class BatchResponse(BaseModel):
    results: List[dict]
    summary: dict
    generated_at: str
    audit_id: str


def _analyse_batch_item(index: int, item: BatchItem, req: BatchRequest) -> dict:
    """Analyse one batch item, capturing errors per item instead of failing the batch."""
    base = {"index": index, "label": item.label, "vaccine": item.vaccine}
    if item.vaccine not in VACCINE_DB:
        return {**base, "status": "error",
                "error": f"Unknown vaccine. Must be one of: {', '.join(VACCINE_DB)}"}
    try:
        ts, temps = parse_csv_text(item.csv_data, tz=req.tz)
        if len(ts) < 2:
            raise ValueError("At least 2 temperature readings required")
        if len(ts) > MAX_READINGS:
            raise ValueError(f"At most {MAX_READINGS} readings per log")
        if (temps < -30).any() or (temps > 60).any():
            raise ValueError("Temperature must be between -30°C and 60°C")
        result = run_analysis(
            vaccine_type=item.vaccine,
            timestamps=ts,
            temperatures_C=temps,
            initial_potency=item.initial_potency,
            n_mc_samples=req.n_mc_samples,
            logger_accuracy_C=req.logger_accuracy_c,
        )
        analysis = AnalysisResponse.from_analysis(result).model_dump(by_alias=True)
        return {**base, "status": "ok", "analysis": analysis}
    except ValueError as e:
        return {**base, "status": "error", "error": str(e)}
    except Exception as e:
        logger.error("batch item %d failed: %s", index, type(e).__name__)
        return {**base, "status": "error", "error": f"{type(e).__name__}: item analysis failed"}


@app.post("/batch-analyse", response_model=BatchResponse, tags=["analysis"])
def batch_analyse(request: BatchRequest):
    """
    Analyse many CSV temperature logs in one request.

    Each item is processed independently; a bad item is reported with
    ``status: "error"`` and does not fail the rest of the batch.
    """
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(
            lambda pair: _analyse_batch_item(pair[0], pair[1], request),
            enumerate(request.batch),
        ))
    summary = {"total": len(results), "use": 0, "investigate": 0, "discard": 0, "errors": 0}
    for r in results:
        if r["status"] == "ok":
            summary[r["analysis"]["decision_output"]["decision"].lower()] += 1
        else:
            summary["errors"] += 1
    return BatchResponse(
        results=results,
        summary=summary,
        generated_at=datetime.now(timezone.utc).isoformat(),
        audit_id=f"batch-{uuid.uuid4().hex[:12]}",
    )


class DHIS2ExportRequest(AnalysisRequest):
    """Analysis request plus DHIS2 reporting context."""
    org_unit: str = Field(
        ..., min_length=1, max_length=200, description="DHIS2 organisation unit UID"
    )
    period: Optional[str] = Field(None, pattern=r"^[0-9]{8}$", description="YYYYMMDD; defaults to today (UTC)")


@app.post("/export/dhis2", tags=["integrations"])
def export_dhis2(request: DHIS2ExportRequest):
    """Run an analysis and return a DHIS2-compatible ``dataValues`` payload."""
    try:
        result = run_analysis(
            vaccine_type=request.vaccine,
            timestamps=request.timestamps,
            temperatures_C=request.temperatures_c,
            initial_potency=request.initial_potency,
            n_mc_samples=request.n_mc_samples,
            logger_accuracy_C=request.logger_accuracy_c,
            seed=request.seed,
        )
        return to_dhis2_payload(result, request.org_unit, request.period)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=f"Invalid export request: {str(e)}")
    except Exception as e:
        logger.error("DHIS2 export failed: %s", type(e).__name__)
        raise HTTPException(status_code=400, detail="Export failed: internal error")


class FHIRExportRequest(AnalysisRequest):
    """Analysis request plus an optional caller-supplied immunization reference."""

    immunization_reference: Optional[str] = Field(
        None,
        max_length=200,
        pattern=r"^Immunization/[A-Za-z0-9\-.]{1,64}$",
        description="Optional FHIR Immunization reference copied unchanged into Observation.focus",
    )

@app.post("/export/fhir", tags=["integrations"])
def export_fhir(request: FHIRExportRequest):
    """Run an analysis and return a FHIR R4 Observation."""
    try:
        result = run_analysis(
            vaccine_type=request.vaccine,
            timestamps=request.timestamps,
            temperatures_C=request.temperatures_c,
            initial_potency=request.initial_potency,
            n_mc_samples=request.n_mc_samples,
            logger_accuracy_C=request.logger_accuracy_c,
            seed=request.seed,
        )
        return to_fhir_observation(
            result,
            immunization_reference=request.immunization_reference,
            effective_timestamp=request.timestamps[-1],
        )
    except ValueError as e:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid export request: {str(e)}",
        )
    except Exception as e:
        logger.error("FHIR export failed: %s", type(e).__name__)
        raise HTTPException(
            status_code=400,
            detail="Export failed: internal error",
        )


@app.get("/vaccines", response_model=VaccinesResponse, tags=["metadata"])
def get_vaccines():
    """
    List all supported vaccines with metadata.

    Returns the 12 UIP-approved vaccines that ColdGuard can analyze.
    """
    vaccines = [
        VaccineInfo(
            key=key,
            name=params.name,
            freeze_sensitive=params.freeze_sensitive,
        )
        for key, params in VACCINE_DB.items()
    ]
    return VaccinesResponse(
        vaccines=sorted(vaccines, key=lambda v: v.key),
        count=len(vaccines),
    )

@app.get("/vaccines/{key}", response_model=VaccineDetail, tags=["metadata"])
def get_vaccine(key: str):
    """
    Return full kinetic parameters and metadata for a specific vaccine.
    """
    normalize_key = next(
        (existing_key for existing_key in VACCINE_DB
         if existing_key.lower() == key.lower()),
         None,
    )
    params = VACCINE_DB.get(normalize_key) if normalize_key else None

    if params is None:
        raise HTTPException(
            status_code=404,
            detail=f"Vaccine '{key}' not found",
        )

    return VaccineDetail(
        key=normalize_key,
        name=params.name,
        Ea_mean=params.Ea_mean,
        Ea_std=params.Ea_std,
        A=params.A,
        A_log_std=params.A_log_std,
        shelf_life_hours=params.shelf_life_hours,
        min_potency_threshold=params.min_potency_threshold,
        ref_temp_K=params.ref_temp_K,
        freeze_sensitive=params.freeze_sensitive,
    )

class JobBatchRequest(BatchRequest):
    """Request model for POST /jobs (supports large district-scale batches)."""
    batch: List[BatchItem] = Field(..., min_length=1, max_length=5000)


class JobSubmitResponse(BaseModel):
    job_id: str
    status: str
    created_at: str
    expires_at: str


class JobProgress(BaseModel):
    completed: int
    total: int
    percent: float


class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    progress: JobProgress
    created_at: str
    updated_at: str
    expires_at: str
    results: Optional[List[dict]] = None
    summary: Optional[dict] = None
    error: Optional[str] = None


job_manager = JobManager(worker_fn=_analyse_batch_item)


@app.post(
    "/jobs",
    response_model=JobSubmitResponse,
    status_code=status.HTTP_202_ACCEPTED,
    tags=["analysis"],
)
def submit_job(request: JobBatchRequest):
    """
    Submit a large batch of CSV temperature logs for asynchronous analysis.

    Returns a ``job_id`` immediately. Poll ``GET /jobs/{job_id}`` for progress
    and results, or ``DELETE /jobs/{job_id}`` to cancel.
    """
    try:
        # Hand workers only the settings they need, not the whole batch, so each
        # task does not pickle every CSV in the request.
        ctx = SimpleNamespace(
            n_mc_samples=request.n_mc_samples,
            logger_accuracy_c=request.logger_accuracy_c,
            tz=request.tz,
        )
        record = job_manager.submit(request.batch, ctx)
    except JobQueueFullError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    return JobSubmitResponse(
        job_id=record["job_id"],
        status=record["status"],
        created_at=record["created_at"],
        expires_at=record["expires_at"],
    )


@app.get("/jobs/{job_id}", response_model=JobStatusResponse, tags=["analysis"])
def get_job_status(job_id: str):
    """Retrieve status, progress, and (when completed) results for an async job."""
    record = job_manager.get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Job not found or expired")
    return JobStatusResponse(**record)


@app.delete("/jobs/{job_id}", response_model=JobStatusResponse, tags=["analysis"])
def cancel_job(job_id: str):
    """Cancel a queued or running async batch job."""
    record = job_manager.cancel_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Job not found or expired")
    return JobStatusResponse(**record)


@app.get("/health", response_model=HealthResponse, tags=["metadata"])
def health():
    """Health check endpoint."""
    return HealthResponse(status="ok", version=__version__)


@app.get("/", tags=["metadata"])
async def root():
    """API documentation is available at /docs."""
    return {
        "name": "ColdGuard API",
        "version": __version__,
        "docs": "/docs",
        "endpoints": {
            "POST /analyse": "Analyze vaccine potency from temperature log",
            "POST /batch-analyse": "Analyse multiple CSV logs in one request",
            "POST /jobs": "Submit a large batch for async analysis",
            "GET /jobs/{job_id}": "Poll async job progress and results",
            "DELETE /jobs/{job_id}": "Cancel an async batch job",
            "GET /vaccines": "List all supported vaccines",
            "GET /vaccines/{key}": "Get full kinetic parameters for a specific vaccine",
            "GET /health": "Health check",
        }
    }


if __name__ == "__main__":
    import uvicorn
    # Loopback by default: the API has no authentication. Set COLDGUARD_HOST=0.0.0.0
    # only behind an authenticating reverse proxy.
    uvicorn.run(app, host=os.environ.get("COLDGUARD_HOST", "127.0.0.1"), port=8000)
