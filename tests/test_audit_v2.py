"""Tests for canonical audit record v2 and `coldguard verify` (#71)."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

from api.main import AnalysisResponse
from core import (
    AUDIT_SCHEMA_VERSION,
    VACCINE_DB,
    build_audit_record,
    compute_audit_hash,
    run_analysis,
)

ROOT = Path(__file__).parent.parent
SAMPLE_CSV = ROOT / "data" / "raw" / "normal_cold_storage.csv"


def _sample_run(**overrides):
    ts = np.array([0.0, 3600.0, 7200.0, 10800.0])
    tc = np.array([4.0, 5.0, 4.5, 4.2])
    kwargs = dict(
        vaccine_type="DPT",
        timestamps=ts,
        temperatures_C=tc,
        initial_potency=1.0,
        n_mc_samples=200,
        logger_accuracy_C=0.5,
        seed=42,
    )
    kwargs.update(overrides)
    return run_analysis(**kwargs)


def test_audit_v2_identical_inputs_identical_hash():
    r1 = _sample_run()
    r2 = _sample_run()
    d1 = r1["decision_output"]
    d2 = r2["decision_output"]
    assert d1.audit_hash == d2.audit_hash
    assert d1.audit_record == d2.audit_record
    assert d1.audit_record["schema_version"] == AUDIT_SCHEMA_VERSION
    assert compute_audit_hash(d1.audit_record) == d1.audit_hash


def test_audit_v2_binds_inputs_and_analysis_parameters():
    base = _sample_run()["decision_output"]

    diff_temp = _sample_run(temperatures_C=np.array([4.0, 5.0, 4.5, 4.3]))["decision_output"]
    diff_ts = _sample_run(timestamps=np.array([0.0, 3600.0, 7200.0, 10801.0]))["decision_output"]
    diff_seed = _sample_run(seed=43)["decision_output"]
    diff_samples = _sample_run(n_mc_samples=250)["decision_output"]
    diff_acc = _sample_run(logger_accuracy_C=0.6)["decision_output"]
    diff_init = _sample_run(initial_potency=0.98)["decision_output"]

    for other in (diff_temp, diff_ts, diff_seed, diff_samples, diff_acc, diff_init):
        assert other.audit_hash != base.audit_hash

    # Little-endian float64 hashing contract.
    expected_ts = hashlib.sha256(np.array([0.0, 3600.0, 7200.0, 10800.0], dtype="<f8").tobytes()).hexdigest()
    assert base.audit_record["timestamps_sha256"] == expected_ts


def test_audit_v2_changes_on_engine_version_or_vaccine_params():
    res = _sample_run()
    d = res["decision_output"]
    params = VACCINE_DB["DPT"]

    alt_version = build_audit_record(
        posterior_summary=res["posterior_summary"],
        vaccine_params=params,
        decision=d.decision,
        vaccine_type="DPT",
        timestamps=np.array([0.0, 3600.0, 7200.0, 10800.0]),
        temperatures_C=np.array([4.0, 5.0, 4.5, 4.2]),
        n_mc_samples=200,
        seed=42,
        logger_accuracy_C=0.5,
        initial_potency=1.0,
        engine_version="9.9.9",
    )
    assert compute_audit_hash(alt_version) != d.audit_hash

    from dataclasses import replace

    alt_params = replace(params, Ea_mean=params.Ea_mean + 100.0)
    alt_param_rec = build_audit_record(
        posterior_summary=res["posterior_summary"],
        vaccine_params=alt_params,
        decision=d.decision,
        vaccine_type="DPT",
        timestamps=np.array([0.0, 3600.0, 7200.0, 10800.0]),
        temperatures_C=np.array([4.0, 5.0, 4.5, 4.2]),
        n_mc_samples=200,
        seed=42,
        logger_accuracy_C=0.5,
        initial_potency=1.0,
    )
    assert alt_param_rec["parameters_sha256"] != d.audit_record["parameters_sha256"]
    assert compute_audit_hash(alt_param_rec) != d.audit_hash


def test_api_response_includes_audit_hash_and_record():
    res = _sample_run()
    resp = AnalysisResponse.from_analysis(res)
    assert resp.decision_output.audit_hash == res["decision_output"].audit_hash
    assert resp.decision_output.audit_record == res["decision_output"].audit_record


def test_cli_verify_roundtrip_and_tamper_detection(tmp_path):
    report_path = tmp_path / "report.json"
    env = {"PYTHONPATH": str(ROOT), "PATH": ""}
    gen = subprocess.run(
        [
            sys.executable,
            str(ROOT / "coldguard_cli.py"),
            "-i", str(SAMPLE_CSV),
            "-v", "DPT",
            "--samples", "200",
            "--seed", "7",
            "--output", str(report_path),
        ],
        capture_output=True, text=True, encoding="utf-8", cwd=ROOT, env=env,
    )
    assert gen.returncode == 0, gen.stderr

    ok_hash = subprocess.run(
        [sys.executable, str(ROOT / "coldguard_cli.py"), "verify", str(report_path)],
        capture_output=True, text=True, encoding="utf-8", cwd=ROOT, env=env,
    )
    assert ok_hash.returncode == 0, ok_hash.stderr
    assert "VERIFIED" in ok_hash.stdout

    ok_rerun = subprocess.run(
        [
            sys.executable, str(ROOT / "coldguard_cli.py"),
            "verify", str(report_path),
            "--input", str(SAMPLE_CSV),
        ],
        capture_output=True, text=True, encoding="utf-8", cwd=ROOT, env=env,
    )
    assert ok_rerun.returncode == 0, ok_rerun.stderr
    assert "VERIFIED" in ok_rerun.stdout

    # Tamper audit_hash -> must exit non-zero.
    tampered = json.loads(report_path.read_text(encoding="utf-8"))
    tampered["decision_output"]["audit_hash"] = "0" * 64
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    bad = subprocess.run(
        [sys.executable, str(ROOT / "coldguard_cli.py"), "verify", str(tampered_path)],
        capture_output=True, text=True, encoding="utf-8", cwd=ROOT, env=env,
    )
    assert bad.returncode == 1
    assert "mismatch" in bad.stderr.lower()

    # Tamper CSV input -> re-run verification must exit non-zero.
    bad_csv = tmp_path / "modified.csv"
    bad_csv.write_text(SAMPLE_CSV.read_text(encoding="utf-8").replace("4.", "9.", 1), encoding="utf-8")
    bad_rerun = subprocess.run(
        [
            sys.executable, str(ROOT / "coldguard_cli.py"),
            "verify", str(report_path),
            "--input", str(bad_csv),
        ],
        capture_output=True, text=True, encoding="utf-8", cwd=ROOT, env=env,
    )
    assert bad_rerun.returncode == 1
    assert "mismatch" in bad_rerun.stderr.lower()
