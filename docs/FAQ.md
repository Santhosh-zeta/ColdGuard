# Frequently Asked Questions

## Installation and setup

### 1. Which Python version do I need?

ColdGuard requires Python 3.11 or newer. Check your version before installing:

```bash
python3 --version
python3 -m pip install -e .
```

If `python3` is older than 3.11, use a Python 3.11+ executable such as `python3.11`.

### 2. Why does Python say `ModuleNotFoundError` or cannot find `core`?

Run commands from the repository root and set `PYTHONPATH` to the current directory:

```bash
cd ColdGuard
PYTHONPATH=. python3 coldguard_cli.py --input data/raw/demo_dpt_power_outage.csv --vaccine DPT
```

The editable install (`pip install -e .`) also installs the package, but `PYTHONPATH=.`
is useful when running the repository scripts directly.

### 3. Which optional extras should I install?

The base install includes everything needed by the CLI and Python API. Install only
the extras for the interface you use:

```bash
pip install -e ".[web]"       # Streamlit web app
pip install -e ".[api]"       # FastAPI service
pip install -e ".[dev]"       # Tests and development tools
pip install -e ".[research]"  # PyMC and ArviZ
```

Combine extras when needed, for example `pip install -e ".[web,api,dev]"`.

## CSV input

### 4. What CSV columns are accepted?

The CSV needs a timestamp column and a temperature column. `timestamp` and
`temperature_celsius` are the clearest names. The parser also accepts `ts`, `time`,
or `datetime` for timestamps, and any temperature column containing `temp` (for
example `temp_c`).

```csv
timestamp,temperature_celsius
2024-01-01T00:00:00,5.0
2024-01-01T01:00:00,5.5
```

### 5. Which timestamp formats and time zones are accepted?

Use ISO-8601 timestamps (`2024-01-01T08:00:00`) or Unix seconds. Unix
milliseconds are also detected when the value has 13 digits. Timestamps with an
explicit offset such as `Z` or `+05:30` keep that offset; timestamp strings
without an offset use `Asia/Kolkata` by default.

```bash
PYTHONPATH=. python3 coldguard_cli.py \
  --input data/raw/demo_dpt_power_outage.csv --vaccine DPT --tz UTC
```

Use an IANA time-zone name such as `Asia/Kolkata`, `UTC`, or `America/New_York`.

### 6. Can I upload Fahrenheit temperatures?

No. ColdGuard expects temperatures in degrees Celsius. Convert Fahrenheit values
before upload with `C = (F - 32) * 5 / 9`, and use a column name containing
`temp`. Automatic Fahrenheit detection and conversion is planned in
[issue #58](https://github.com/Santhosh-zeta/ColdGuard/issues/58).

```csv
timestamp,temp_c
2024-01-01T00:00:00,5.0
2024-01-01T01:00:00,5.5
```

### 7. What delimiters and decimal formats are accepted?

Comma, semicolon, tab, and pipe delimiters are detected automatically. Decimal
points and decimal commas are accepted, so `5.2` and `5,2` both parse as 5.2.
UTF-8 BOM and common Windows encodings are also handled.

### 8. How can I check a CSV before analysing it?

Use `--validate-only` to check the file without running potency analysis:

```bash
PYTHONPATH=. python3 coldguard_cli.py \
  --input data/raw/demo_dpt_power_outage.csv --validate-only
```

The validator reports missing columns, invalid values, duplicate or out-of-order
timestamps, and large logging gaps.

## Results and interpretation

### 9. Why did ColdGuard return `INVESTIGATE`?

`INVESTIGATE` means the Monte Carlo probability that potency remains above the
vaccine's minimum threshold is between 70% and 90%. It is an uncertainty
warning—not a conclusion that the vaccine is unusable. Follow your programme's
SOPs and consult a cold-chain supervisor before deciding.

The CLI can also return `INVESTIGATE` when a `USE` result has an unmonitored
gap longer than 24 hours. This gap rule prevents a hidden excursion from being
silently approved.

### 10. Why do results differ slightly between runs?

ColdGuard samples kinetic parameters and logger uncertainty with a random number
generator. A run without a seed can therefore produce small differences in the
potency estimate and confidence interval. Supply the same `--seed` for
byte-identical output:

```bash
PYTHONPATH=. python3 coldguard_cli.py \
  --input data/raw/demo_dpt_power_outage.csv --vaccine DPT --seed 42
```

### 11. What is the difference between MKT and the potency estimate?

MKT is a single equivalent temperature for the whole log. It is shown as a
baseline comparison, but it loses the timing and shape of each excursion and
does not provide an uncertainty interval. ColdGuard's potency estimate integrates
the full temperature trajectory and propagates parameter and sensor uncertainty
through Monte Carlo sampling.

### 12. Is ColdGuard a medical device?

No. ColdGuard is a research prototype and decision-support tool, not a certified
medical device. It does not replace programme SOPs, a qualified cold-chain
officer's judgement, or any required VVM or laboratory checks.
