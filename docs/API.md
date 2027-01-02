# ColdGuard API Reference

This document covers two interfaces:

1. **REST API** (`api/main.py`): a self-hosted FastAPI service for integrating ColdGuard into other systems.
2. **Python API** (`core/`): the scientific engine, for scripts, notebooks and the CLI.

---

# REST API

A FastAPI service that wraps the Python engine. It accepts a temperature log and a vaccine code and returns the potency estimate, a USE / INVESTIGATE / DISCARD decision, and supporting details as JSON.

- Base URL (local): `http://localhost:8000`
- Interactive docs (Swagger UI): `http://localhost:8000/docs`
- OpenAPI schema: `http://localhost:8000/openapi.json`
- Authentication: none in the current base branch. Optional bearer authentication is tracked separately in PR #196; use a trusted authenticating reverse proxy before exposing this revision publicly.
- Rate limiting: enabled by default (120 requests per 60 seconds per client IP, except `GET /health`), configurable via environment variables.
- Content type: `application/json` for all request bodies and responses.

## Running the server

From the repository root:

```bash
# Install dependencies (includes fastapi, uvicorn, pydantic and the engine's numerical libraries)
pip install -e ".[api]"

# Start the server with auto-reload for development
python -m uvicorn api.main:app --reload --port 8000 --no-proxy-headers
```

For a production-style run without auto-reload:

```bash
python -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --workers 1 --no-proxy-headers
```

`--host 0.0.0.0` listens on every interface. The API has no authentication, so do this only behind an authenticating reverse proxy. With Docker, `docker compose up api` publishes the API on `127.0.0.1:8000` only.

> **Note:** Keep `--workers 1` when using the in-memory `/jobs` queue (multi-worker deployments do not share job state).

Running `python api/main.py` also starts the server, on `127.0.0.1:8000` (set `COLDGUARD_HOST=0.0.0.0` to listen on all interfaces, only behind an authenticating proxy).

Quick check that the server is up:

```bash
curl http://localhost:8000/health
# {"status":"ok","version":"0.2.1"}
```

## Self-hosted rate limiting

The API has a dependency-free, in-process sliding-window limiter. Except for
`GET /health`, each request counts toward a per-client IP quota. When the
quota is exhausted, it responds with HTTP 429, a JSON `detail` string (the
same error response envelope as `POST /jobs`), and a `Retry-After` header.

Environment variables:

| Setting | Default | Purpose |
|---|---|---|
| `COLDGUARD_RATE_LIMIT_REQUESTS` | `120` | Allowed requests per client within the window |
| `COLDGUARD_RATE_LIMIT_WINDOW_SECONDS` | `60` | Sliding-window length in seconds |
| `COLDGUARD_RATE_LIMIT_MAX_CLIENTS` | `4096` | Maximum active client buckets in memory |
| `COLDGUARD_TRUST_PROXY` | unset / false | Trust the first IP in `X-Forwarded-For` |

All numeric settings must be **positive integers**. Example:

```bash
export COLDGUARD_RATE_LIMIT_REQUESTS=30
export COLDGUARD_RATE_LIMIT_WINDOW_SECONDS=60
export COLDGUARD_RATE_LIMIT_MAX_CLIENTS=4096
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers
```

**Proxy security:** Uvicorn has its own proxy-header rewriting (enabled by default); run it with `--no-proxy-headers` as in the commands above so only this API's explicit proxy-trust setting determines the rate-limit identity. Leave `COLDGUARD_TRUST_PROXY` unset unless all traffic
arrives via a trusted reverse proxy that **overwrites** any incoming
`X-Forwarded-For` from clients. Otherwise attackers could rotate forged
IP addresses to evade throttling. When disabled, forwarded headers are ignored
and the direct peer address defines the quota.

The limiter stores only IPs and monotonic timestamps, never request payloads or
API credentials. Reaching the bucket memory cap denies new identities rather
than evicting active clients. Counters are process-local and reset on restart;
multiple Uvicorn workers or hosts do **not** share their counters. For strict
distributed limits use an external gateway or shared rate limiter. Rate limits
do not replace the total request-body and computational-work caps being
implemented separately in #76.

---

## Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/` | Service name, version and a list of endpoints |
| `GET` | `/health` | Liveness check |
| `GET` | `/vaccines` | List the supported vaccines and whether each is freeze-sensitive |
| `GET` | `/vaccines/{key}` | Get full kinetic parameters for specific vaccine |
| `POST` | `/analyse` | Analyse a temperature log and return potency and a decision |
| `POST` | `/batch-analyse` | Analyse up to 100 CSV logs in one request; see [`POST /batch-analyse`](#post-batch-analyse) |
| `POST` | `/export/dhis2` | Analyse a log and return a DHIS2 `dataValues` payload; see [`POST /export/dhis2`](#post-exportdhis2) |
| `POST` | `/jobs` | Submit up to 5,000 CSV logs for asynchronous analysis; see [Async batch jobs](#async-batch-jobs-rest-api) |
| `GET` | `/jobs/{job_id}` | Poll an async job's progress and results |
| `DELETE` | `/jobs/{job_id}` | Cancel an async job |

---

### `GET /health`

Liveness check.

**Response `200`**

| Field | Type | Description |
|-------|------|-------------|
| `status` | string | Always `"ok"` when the service is running |
| `version` | string | ColdGuard package version, e.g. `"0.2.1"` |

```bash
curl http://localhost:8000/health
```

```json
{"status": "ok", "version": "0.2.1"}
```

---

### `GET /vaccines`

Lists every vaccine code accepted by `POST /analyse`.

**Response `200`**

| Field | Type | Description |
|-------|------|-------------|
| `vaccines` | array | Vaccine objects, sorted by `key` |
| `vaccines[].key` | string | Vaccine code to pass as `vaccine` in `/analyse` |
| `vaccines[].name` | string | Full vaccine name |
| `vaccines[].freeze_sensitive` | boolean | `true` if freezing damages the vaccine |
| `count` | integer | Number of vaccines returned (12) |

```bash
curl http://localhost:8000/vaccines
```

```json
{
  "vaccines": [
    {"key": "BCG", "name": "Bacillus Calmette-Guérin", "freeze_sensitive": false},
    {"key": "DPT", "name": "DPT (Diphtheria-Pertussis-Tetanus)", "freeze_sensitive": true},
    {"key": "HepB", "name": "Hepatitis B", "freeze_sensitive": true}
  ],
  "count": 12
}
```

The list is abbreviated above. The full response contains all 12 entries.

---

### `GET /vaccines/{key}`

Returns the complete kinetic parameters for a specific vaccine.

Vaccine identifiers are case-insensitive. For example, `DPT`, `dpt` and `DPt` resolve to the same vaccine. The response returns the canonical vaccine key.

**Path Parameters**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `key` | string | yes | Vaccine identifier, e.g. `DPT`, `OPV`, `HepB` |

**Response `200`**

| Field | Type | Description |
|-------|------|-------------|
| `key` | string | Canonical vaccine identifier |
| `name` | string | Full vaccine name |
| `Ea_mean` | number | Mean activation energy [J/mol] |
| `Ea_std` | number | Standard deviation of activation energy [J/mol] |
| `A` | number | Arrhenius pre-exponential factor [1/hr] |
| `A_log_std` | number | Standard deviation of log(A) |
| `shelf_life_hours` | number | Nominal shelf life [hours] |
| `ref_temp_K` | number | Reference temperature [K] |
| `min_potency_threshold` | number | Minimum acceptable potency fraction |
| `freeze_sensitive` | boolean | Whether freezing damages this vaccine |

**Example Request**

```bash
curl http://localhost:8000/vaccines/HepB
```

**Example Response**

```json
{
    "key":"HepB",
    "name":"Hepatitis B",
    "Ea_mean":70000.0,
    "Ea_std":4500.0,
    "A":180700000.0,
    "A_log_std":0.16,
    "shelf_life_hours":17280.0,
    "ref_temp_K":278.15,
    "min_potency_threshold":0.8,
    "freeze_sensitive":true
}
```

**Example: Case-insensitive identifier**

```bash
curl http://localhost:8000/vaccines/hepb
```

This returns the same vaccine details as `/vaccines/HepB`, with `"key": "HepB"` in the response.

**Errors**

| Status | When | Body |
|--------|------|------|
| `404 Not Found` | The requested vaccine identifier does not exist | `{"detail": "Vaccine 'XYZ' not found"}` |

### `POST /analyse`

Estimates vaccine potency from a temperature log.

**Request body**

| Field | Type | Required | Default | Constraints | Description |
|-------|------|----------|---------|-------------|-------------|
| `vaccine` | string | yes | | Must be a key from `GET /vaccines` | Vaccine code, e.g. `"DPT"` |
| `timestamps` | array of number | yes | | 2 to 100,000 values, strictly increasing; same length as `temperatures_c` | Unix time in seconds for each reading |
| `temperatures_c` | array of number | yes | | 2 to 100,000 values; each between -30 and 60 | Temperature in °C for each reading |
| `n_mc_samples` | integer | no | `1000` | 100 to 100000 | Number of Monte Carlo samples for uncertainty propagation |
| `initial_potency` | number | no | `1.0` | 0 to 1 | Potency fraction at manufacture (1.0 = 100%) |
| `logger_accuracy_c` | number | no | `0.5` | 0.1 to 2.0 | Temperature sensor uncertainty in °C |
| `seed` | integer | no | derived from the inputs | 0 or more | Random seed for the Monte Carlo step. Without it, a seed is derived from the request, so the same request always gives the same result. |

Notes:
- `timestamps` are read as Unix seconds. A 1-hour logging interval is 3600 seconds apart.
- Larger `n_mc_samples` gives smoother confidence intervals but takes longer to compute.

**Response `200`**

| Field | Type | Description |
|-------|------|-------------|
| `vaccine` | string | Vaccine code that was analysed |
| `vaccine_name` | string | Full vaccine name |
| `decision_output` | object | The decision and its supporting values (see below) |
| `decision_output.decision` | string | `"USE"`, `"INVESTIGATE"` or `"DISCARD"` |
| `decision_output.estimated_potency_pct` | number | Estimated potency, in percent |
| `decision_output.ci_90` | array of 2 numbers | 90% confidence interval for potency, in percent, as `[lower, upper]` |
| `decision_output.confidence` | number | Probability that the decision is correct, from 0 to 1 |
| `decision_output.explanation` | string | Plain-language recommendation |
| `decision_output.audit_hash` | string | SHA-256 hash of the posterior summary, for audit trails |
| `potency_mean_pct` | number | Posterior mean potency (Monte Carlo) in percent. |
| `mkt_C` | number | WHO Mean Kinetic Temperature for the log, in °C |
| `point_estimate_potency` | number | Point-estimate potency as a fraction from 0 to 1 |
| `seed` | integer | The seed used for the Monte Carlo step (yours, or the derived one) |
| `freeze_events` | array of object | Runs of readings below 0 °C (empty if none). Each object has `start_index`, `end_index` (reading indices), `min_temp_C` and `duration_readings`. |
| `data_quality_warnings` | array of string | Warnings about the input log, such as gaps over 4 hours or out-of-range values |
| `logging_gaps` | array of object | Gaps over 4 hours. Each object has `index_before`, `index_after` (reading indices) and `duration_hours`. A gap over 24 hours turns a USE into INVESTIGATE. |
| `segment_attribution` | array of object | Per-interval breakdown of degradation (see below) |

Each element of `segment_attribution`:

| Field | Type | Description |
|-------|------|-------------|
| `start_ts`, `end_ts` | number | Interval start and end, Unix seconds |
| `start_temp_C`, `end_temp_C`, `mean_temp_C` | number | Temperatures at the interval boundaries and their mean, °C |
| `duration_hours` | number | Interval length in hours |
| `degradation_contribution` | number | Absolute degradation for this interval |
| `degradation_fraction` | number | Share of total degradation; all fractions sum to 1.0 |

**Errors**

| Status | When | Body |
|--------|------|------|
| `422 Unprocessable Entity` | A field is missing, has the wrong type, or breaks a constraint above (unknown vaccine, mismatched list lengths, temperature out of range, timestamps not increasing, and so on) | FastAPI validation detail, with `loc` and `msg` for each problem |
| `422 Unprocessable Entity` | The engine rejected the log (for example non-finite values) | `{"detail": "Invalid analysis request: <reason>"}` |
| `400 Bad Request` | An unexpected error inside the engine. Details are logged on the server, not returned. | `{"detail": "Analysis failed: internal error"}` |

#### Example request

This example has 12 hourly readings. Readings of 14.3 °C between hours 4 and 7 represent a short excursion.

```bash
curl -X POST http://localhost:8000/analyse \
  -H "Content-Type: application/json" \
  -d '{
    "vaccine": "DPT",
    "timestamps": [1694592000, 1694595600, 1694599200, 1694602800, 1694606400, 1694610000, 1694613600, 1694617200, 1694620800, 1694624400, 1694628000, 1694631600],
    "temperatures_c": [5.0, 5.2, 4.9, 5.1, 14.3, 14.3, 14.3, 14.3, 5.0, 4.8, 5.1, 5.0],
    "n_mc_samples": 1000
  }'
```

#### Example response (abbreviated)

```json
{
  "vaccine": "DPT",
  "vaccine_name": "DPT (Diphtheria-Pertussis-Tetanus)",
  "decision_output": {
    "decision": "USE",
    "estimated_potency_pct": 99.897,
    "ci_90": [99.639, 99.998],
    "confidence": 1.0,
    "explanation": "ColdGuard estimates DPT (Diphtheria-Pertussis-Tetanus) potency at 99.9% (90% CI: 99.6–100.0%). ... The batch may be used if no other concerns apply (check VVM status).",
    "audit_hash": "70f93749dd6b031868e0b0655905b844dab4411342de9e2a61b45f60cff390c2"
  },
  "potency_mean_pct": 99.897,
  "mkt_C": 9.627,
  "point_estimate_potency": 0.99974,
  "seed": 2840777999108166677,
  "freeze_events": [],
  "data_quality_warnings": [],
  "logging_gaps": [],
  "segment_attribution": [
    {
      "start_ts": 1694592000.0,
      "end_ts": 1694595600.0,
      "start_temp_C": 5.0,
      "end_temp_C": 5.2,
      "mean_temp_C": 5.1,
      "duration_hours": 1.0,
      "degradation_contribution": 1.31e-05,
      "degradation_fraction": 0.0512
    }
  ]
}
```

The `segment_attribution` array contains one entry per interval, so the full response has 11 entries. The values above are from a run of this example against v0.2.0 (numbers rounded); because the seed is derived from the request, you should get the same values.

#### Example: invalid vaccine

```bash
curl -X POST http://localhost:8000/analyse \
  -H "Content-Type: application/json" \
  -d '{"vaccine": "XYZ", "timestamps": [1694592000, 1694595600], "temperatures_c": [5.0, 5.2]}'
```

```
HTTP/1.1 422 Unprocessable Entity
...
"msg": "Value error, Unknown vaccine. Must be one of: DPT, OPV, MMR, BCG, HepB, IPV, Rotavirus, PCV, YF, JE, Typhoid, MenA"
```

#### Example: Python client

`httpx` is installed by the `dev` extra; `requests` works the same way.

```python
import httpx

payload = {
    "vaccine": "DPT",
    "timestamps": [1694592000, 1694595600, 1694599200],
    "temperatures_c": [5.2, 6.1, 4.8],
    "n_mc_samples": 1000,
}
resp = httpx.post("http://localhost:8000/analyse", json=payload, timeout=60)
resp.raise_for_status()
result = resp.json()
print(result["decision_output"]["decision"], result["decision_output"]["estimated_potency_pct"])
```

---

### `GET /`

Returns the service name, version, the path to the interactive docs, and a short list of endpoints. Useful as a quick discovery check.

---

## `POST /batch-analyse`

Analyse many lots in one request (hospital audits, CI pipelines). Each item carries CSV text with a timestamp column and a temperature column. Pass an optional top-level `tz` IANA timezone (default `"Asia/Kolkata"`) to control how naive CSV timestamps are interpreted. Items are processed independently: a bad item is returned with `"status": "error"` and an `"error"` message, and does not fail the batch. Limits: 1 to 100 items, at most 5,000,000 characters of CSV and 100,000 readings per item, and `label` up to 200 characters. Each item takes `vaccine`, `csv_data`, optional `initial_potency` and optional `label`; `n_mc_samples`, `logger_accuracy_c` and `tz` apply to the whole batch. Batch items have no `seed` field: each item's seed is derived from its inputs.

The CSV parser accepts a `timestamp` column (ISO 8601 or Unix seconds; `ts`, `time` and `datetime` also work) and a temperature column (`temperature_celsius` or any name containing `temp`), with comma, semicolon, tab or pipe delimiters and dot or comma decimals.

```bash
curl -X POST http://localhost:8000/batch-analyse \
  -H "Content-Type: application/json" \
  -d '{
    "batch": [
      {"vaccine": "DPT", "label": "lot-A", "csv_data": "timestamp,temperature_celsius\n1694592000,5.0\n1694595600,6.0\n1694599200,4.5"},
      {"vaccine": "BCG", "csv_data": "timestamp,temperature_celsius\n1694592000,5.0\n1694595600,5.5"}
    ],
    "n_mc_samples": 1000
  }'
```

Response:

```json
{
  "results": [{"index": 0, "label": "lot-A", "vaccine": "DPT", "status": "ok", "analysis": {"...": "same shape as POST /analyse"}}],
  "summary": {"total": 2, "use": 2, "investigate": 0, "discard": 0, "errors": 0},
  "generated_at": "2026-11-09T07:00:00+00:00",
  "audit_id": "batch-1a2b3c4d5e6f"
}
```

## `POST /export/dhis2`

Runs an analysis (same body as `POST /analyse`, including `seed`) plus `org_unit` (DHIS2 organisation unit UID) and optional `period` (`YYYYMMDD`, default today in UTC). Returns a DHIS2 `dataValues` payload with the data elements `CG_DECISION`, `CG_POTENCY_MEAN`, `CG_CI90_LOWER`, `CG_CI90_UPPER`, `CG_VACCINE_TYPE` and `CG_AUDIT_HASH`, ready to POST to DHIS2's `/api/dataValueSets`. The same conversion is available in Python as `core.export.to_dhis2_payload(result, org_unit, period)`. You must create matching data elements in your DHIS2 instance.

```bash
curl -X POST http://localhost:8000/export/dhis2 \
  -H "Content-Type: application/json" \
  -d '{"vaccine": "DPT", "timestamps": [1694592000, 1694595600], "temperatures_c": [5.0, 5.2], "org_unit": "abc123", "period": "20261221"}'
```

```json
{
  "dataValues": [
    {"dataElement": "CG_DECISION", "value": "USE", "period": "20261221", "orgUnit": "abc123"},
    {"dataElement": "CG_POTENCY_MEAN", "value": "100.0", "period": "20261221", "orgUnit": "abc123"}
  ]
}
```

The response above is abbreviated; it has one entry for each of the six data elements.

---

# Python API (`core/`)

## Top-level function

### `core.utils.run_analysis`

```python
run_analysis(
    vaccine_type: str,
    timestamps: np.ndarray,
    temperatures_C: np.ndarray,
    initial_potency: float = 1.0,
    n_mc_samples: int = 5000,
    logger_accuracy_C: float = 0.5,
    rng: np.random.Generator | None = None,
    seed: int | None = None,
) -> AnalysisResult   # a TypedDict
```

Run the full ColdGuard pipeline: Arrhenius integration → Monte Carlo uncertainty propagation → decision.

**Parameters:**
- `vaccine_type` — vaccine code string, one of: `"DPT"`, `"OPV"`, `"MMR"`, `"BCG"`, `"HepB"`, `"IPV"`, `"Rotavirus"`, `"PCV"`, `"YF"`, `"JE"`, `"Typhoid"`, `"MenA"`
- `timestamps` — Unix timestamps in seconds (float64 ndarray), monotonically increasing
- `temperatures_C` — temperature readings in Celsius (float64 ndarray), same length as `timestamps`
- `initial_potency` — fraction of initial potency at manufacturing date (default 1.0 = 100%)
- `n_mc_samples` — number of Monte Carlo samples (default 5000, use 1000 for mobile)
- `logger_accuracy_C` — logger measurement uncertainty in °C (default 0.5)
- `rng` — a `numpy.random.Generator` to use for sampling (takes precedence over `seed`)
- `seed` — integer seed; the same seed gives identical output. If neither `rng` nor `seed` is given, a seed is derived from the inputs.

Raises `ValueError` for an unknown vaccine, mismatched lengths, fewer than 2 readings, non-finite values, or timestamps that are not strictly increasing.

**Returns dict with keys:**
- `vaccine_type` — str
- `vaccine_name` — str (full name)
- `data_quality_warnings` — list[str]
- `freeze_events` — list[dict] with `start_index`, `end_index`, `min_temp_C`, `duration_readings`
- `logging_gaps` — list[dict] with `index_before`, `index_after`, `duration_hours` (gaps over 4 h)
- `point_estimate_potency` — float, potency using nominal Ea/A (no uncertainty), including freeze damage
- `freeze_damage_retention` — float, the fraction retained after freeze damage (1.0 if none or not freeze-sensitive)
- `mkt_C` — float, WHO Mean Kinetic Temperature in °C
- `mkt_potency_estimate` — float, potency estimated via MKT baseline
- `segment_attribution` — list[dict] (see below)
- `posterior_summary` — dict (see below)
- `decision_output` — `DecisionOutput` dataclass
- `potency_samples` — np.ndarray of n_mc_samples potency values
- `seed` — int, the seed used (`None` if you passed `rng`)

### `core.decision.make_decision`

`make_decision(posterior_summary, vaccine_params, segment_attribution, *,
freeze_events=None, freeze_damage_retention=1.0)` accepts optional freeze
context for its primary-cause explanation. `run_analysis` supplies this context
automatically. Existing three-argument callers retain the thermal-segment explanation.

For freeze-sensitive vaccines, freeze exposure is named when its modeled loss
(`1 - freeze_damage_retention`) exceeds the total thermal loss
(`1 - exp(-sum(segment degradation_contribution))`). The text reports the minimum
observed freeze temperature, the elapsed intervals used by the freeze model
(an interval counts if either endpoint is below 0°C), and the freeze-only potency
loss percentage. Otherwise, the existing thermal explanation is used. This changes
explanatory text only; potency estimates, decision thresholds, and audit hashes
are unchanged.

---

## Data classes

### `VaccineParams`

```python
@dataclass
class VaccineParams:
    name: str                    # Full vaccine name
    Ea_mean: float               # Mean activation energy [J/mol]
    Ea_std: float                # Std deviation of Ea [J/mol]
    A: float                     # Pre-exponential factor [hr⁻¹]
    A_log_std: float             # Log-scale std of A
    shelf_life_hours: float      # Shelf life at ref_temp_K
    ref_temp_K: float            # Reference temperature [K]
    min_potency_threshold: float # Minimum acceptable potency fraction
    freeze_sensitive: bool       # Whether freezing damages this vaccine
```

### `DecisionOutput`

```python
@dataclass
class DecisionOutput:
    decision: Decision                      # USE, INVESTIGATE, or DISCARD
    confidence: float                       # Probability decision is correct [0–1]
    estimated_potency_pct: float            # Mean potency [%]
    ci_90: tuple[float, float]             # (lower, upper) 90% CI [%]
    primary_degradation_cause: str          # Human-readable cause description
    natural_language_explanation: str       # Full recommendation text
    audit_hash: str                         # SHA256 of posterior summary
```

### `Decision` (enum)

```python
class Decision(Enum):
    USE = "USE"
    INVESTIGATE = "INVESTIGATE"
    DISCARD = "DISCARD"
```

---

## Posterior summary dict

Keys returned by `compute_posterior_summary(samples, threshold=None)`:

| Key | Description |
|-----|-------------|
| `mean` | Mean potency fraction |
| `median` | Median potency fraction |
| `ci_90_lower` | 5th percentile |
| `ci_90_upper` | 95th percentile |
| `ci_95_lower` | 2.5th percentile |
| `ci_95_upper` | 97.5th percentile |
| `prob_above_80pct` | P(potency ≥ 80%) |
| `prob_above_67pct` | P(potency ≥ 67%) |
| `prob_above_threshold` | P(potency ≥ `threshold`); only present when `threshold` is given. `run_analysis` passes the vaccine's own minimum, and the decision uses this value. |
| `std` | Standard deviation |

---

## Segment attribution list

Each element of `segment_attribution` is a dict:

| Key | Description |
|-----|-------------|
| `start_ts` | Segment start (Unix seconds) |
| `end_ts` | Segment end (Unix seconds) |
| `start_temp_C` | Temperature at start [°C] |
| `end_temp_C` | Temperature at end [°C] |
| `mean_temp_C` | Average temperature [°C] |
| `duration_hours` | Duration [hours] |
| `degradation_contribution` | Absolute degradation D for this segment |
| `degradation_fraction` | Fraction of total D (sums to 1.0) |

---

## Parsing utilities

### `parse_csv_log(filepath, tz="Asia/Kolkata") -> (timestamps, temperatures_C)`

Parse a CSV (a path or an open file object) with a `timestamp` column (ISO 8601 or Unix seconds; `ts`, `time` and `datetime` also work) and a temperature column (`temperature_celsius`, or any name containing `temp`). Naive timestamps (without an explicit UTC offset) are interpreted in `tz` (default `"Asia/Kolkata"`). Comma, semicolon, tab and pipe delimiters, decimal commas, a UTF-8 BOM and cp1252 files are handled. Raises `ValueError` with the columns found or the offending row.

An explicit `temperature_celsius` column takes priority, even if `temp_f` comes first. Otherwise, the first matching temperature column is used. If its header indicates Fahrenheit (for example `temp_f`, `Temp (F)`, `temperature_degF` or `°F`), the parser converts the readings to Celsius and emits one `UserWarning` per file.

### `parse_json_log(data_dict, tz="Asia/Kolkata") -> (timestamps, temperatures_C)`

Parse a dict (for example loaded from JSON) with parallel lists:
```json
{
  "timestamps": ["2024-09-01T08:00:00", "2024-09-01T09:00:00"],
  "temperatures_C": [4.2, 4.1]
}
```
`timestamps` may be ISO 8601 strings or Unix seconds. As with `parse_csv_log`, naive ISO strings (without an offset) are interpreted in `tz` (default `"Asia/Kolkata"`); strings with an offset and Unix seconds are used as given.

### `validate_temperature_log(timestamps, temperatures) -> list[str]`

Returns a list of warning strings for: fewer than 2 readings, timestamps that are not strictly increasing, temperatures outside −30 to 60 °C, and gaps over 4 hours.

---

## Low-level functions

### `arrhenius_k(T_kelvin, Ea, A) -> float`
Compute rate constant at temperature T_kelvin [K].

### `integrate_degradation(timestamps, temperatures_C, Ea, A) -> float`
Compute cumulative degradation integral using trapezoidal rule. Returns D such that `P = exp(-D)`.

### `compute_mkt(temperatures_C, Ea=83000, timestamps=None) -> float`
Compute WHO Mean Kinetic Temperature in °C. Pass `timestamps` to weight each reading by time, which matters for irregular logging intervals; `run_analysis` does.

### `derive_A_from_shelf_life(shelf_life_hours, T_ref_C, min_potency, Ea) -> float`
Derive pre-exponential A from labeled shelf-life specification.

### `monte_carlo_potency_distribution(timestamps, temperatures_C, vaccine_params, n_samples=5000, initial_potency=1.0, logger_accuracy_C=0.5, rng=None) -> np.ndarray`
Run Monte Carlo uncertainty propagation. Returns an array of potency samples.

---

## Async Batch Jobs (REST API)

For large district-scale audits (up to 5,000 lots per request), use the asynchronous job endpoints instead of synchronous `POST /batch-analyse`:

- `POST /jobs` — Submit a batch of CSV logs. Returns `202 Accepted` with `job_id`, `status: "queued"`, `created_at`, and `expires_at` (or `429 Too Many Requests` if `COLDGUARD_JOB_MAX_ACTIVE` is reached).
- `GET /jobs/{job_id}` — Poll job status (`queued`, `running`, `completed`, `cancelled`, `failed`), progress (`completed`, `total`, `percent`), and `results` + `summary` once completed. Returns `404` if not found or expired.
- `DELETE /jobs/{job_id}` — Cancel a queued or running job. An item already running in a worker finishes before a cancel takes effect; remaining chunks are skipped. Returns `404` if not found or expired.

### Configuration

- `COLDGUARD_JOB_TTL_SECONDS` (default: `3600`) — Time-to-live in seconds before completed/cancelled job results are purged.
- `COLDGUARD_JOB_WORKERS` (default: `2`) — Worker pool size for the executor (`ProcessPoolExecutor` with `spawn` on POSIX, `ThreadPoolExecutor` on Windows).
- `COLDGUARD_JOB_BACKEND` (default: `process` on POSIX, `thread` on Windows) — Execution backend (`process` or `thread`).
- `COLDGUARD_JOB_MAX_ACTIVE` (default: `10`) — Maximum concurrent active (`queued` / `running`) jobs before `POST /jobs` returns `429`.

### Privacy & Data Retention

All job state and results are held **in-memory per process** (no Redis or disk persistence) and expire automatically after `COLDGUARD_JOB_TTL_SECONDS`. Because the store is per-process, running more than one `uvicorn` worker or restarting a pod will cause `GET /jobs/{id}` to return `404` for jobs created on another worker or before the restart. No CSV payloads, facility labels, or patient data are written to disk or emitted in job logs.

### Load Testing Notes

When benchmarking `POST /jobs` with `locust` or `k6`:
- Keep `n_mc_samples` at `1000` (default) for throughput testing; Monte Carlo sampling dominates CPU time.
- Tune `COLDGUARD_JOB_WORKERS` to match available CPU cores.
- Monitor memory usage if submitting multiple 5,000-lot batches concurrently, and lower `COLDGUARD_JOB_TTL_SECONDS` if results are retrieved immediately after completion.
