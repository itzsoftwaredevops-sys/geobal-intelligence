"""Phase 25E tests: CropVision subprocess isolation, hard timeout, and reaping (ISO-01..27)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from services.cropvision.app.worker_process import ProcessIsolatedInferenceSupervisor

REPO_ROOT = Path(__file__).resolve().parents[3]


def _make_png() -> bytes:
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(34, 139, 34)).save(buf, format="PNG")
    return buf.getvalue()


def test_iso01_to_iso03_real_child_process_not_trained_and_secret_free(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CROPVISION_SERVICE_TOKEN", "TOP_SECRET_CV_CANARY_TOKEN_123456")
    monkeypatch.setenv("PYTHONPATH", str(REPO_ROOT))
    # Run the trusted child module via sys.executable -m services.cropvision.app.worker_process
    sup = ProcessIsolatedInferenceSupervisor(
        max_upload_bytes=1024 * 1024,
        worker_timeout_seconds=10.0,
        worker_module="services.cropvision.app.worker_process",
    )
    out = sup.predict(_make_png(), crop_code="maize")
    assert out.status == "NOT_TRAINED"
    assert out.model_version == "none"
    assert out.quality is not None
    assert out.quality.quality_status in {"PASSED", "POOR_QUALITY_RECAPTURE"}
    assert isinstance(out.quality.blur_variance, float)
    assert isinstance(out.quality.mean_brightness, float)
    snap = sup.snapshot_counters()
    assert snap["process_started"] == 1
    assert snap["process_completed"] == 1
    assert snap["process_reaped"] == 1
    assert snap["active_processes"] == 0
    sup.shutdown()

    # Default invocation (script path fallback when worker_module is omitted)
    sup_default = ProcessIsolatedInferenceSupervisor(
        max_upload_bytes=1024 * 1024,
        worker_timeout_seconds=10.0,
    )
    out_default = sup_default.predict(_make_png(), crop_code="rice")
    assert out_default.status == "NOT_TRAINED"
    assert out_default.quality is not None
    assert sup_default.snapshot_counters()["process_reaped"] == 1
    sup_default.shutdown()


def test_iso07_to_iso21_timeout_kill_reap_crash_malformed_and_ipc_bounds() -> None:
    # ISO-11/12/13: Real hung child process MUST be terminated and reaped!
    hang_cmd = [sys.executable, "-c", "import time; time.sleep(30)"]
    sup_hang = ProcessIsolatedInferenceSupervisor(
        max_upload_bytes=1024,
        worker_timeout_seconds=0.3,
        worker_command_override=hang_cmd,
    )
    out_to = sup_hang.predict(b"abc", crop_code="maize")
    assert out_to.status == "MODEL_UNAVAILABLE"
    assert "WORKER_EXECUTION_TIMEOUT" in out_to.uncertainty_flags
    s_hang = sup_hang.snapshot_counters()
    assert s_hang["process_terminated"] == 1
    assert s_hang["process_reaped"] == 1
    assert s_hang["active_processes"] == 0

    # ISO-09/10/21: Crash detection & bounded restart guard
    crash_cmd = [sys.executable, "-c", "import sys; sys.exit(42)"]
    sup_crash = ProcessIsolatedInferenceSupervisor(
        max_upload_bytes=1024,
        worker_timeout_seconds=5.0,
        worker_command_override=crash_cmd,
        max_consecutive_failures=2,
    )
    c1 = sup_crash.predict(b"x")
    c2 = sup_crash.predict(b"x")
    c3 = sup_crash.predict(b"x")
    assert "WORKER_PROCESS_FAILED" in c1.uncertainty_flags
    assert "WORKER_PROCESS_FAILED" in c2.uncertainty_flags
    assert "WORKER_RESTART_LIMIT_REACHED" in c3.uncertainty_flags
    assert sup_crash.snapshot_counters()["process_reaped"] == 2
    assert sup_crash.snapshot_counters()["process_restart_blocked"] == 1

    # ISO-19: Malformed IPC output rejected safely
    bad_out_cmd = [sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'junk')"]
    sup_bad = ProcessIsolatedInferenceSupervisor(
        max_upload_bytes=1024,
        worker_timeout_seconds=5.0,
        worker_command_override=bad_out_cmd,
    )
    b_out = sup_bad.predict(b"x")
    assert "WORKER_MALFORMED_RESPONSE" in b_out.uncertainty_flags

    # ISO-18: Oversized IPC payload rejected before spawning process
    with pytest.raises(ValueError, match="max_upload_bytes"):
        sup_bad.predict(b"x" * 2048)
    assert sup_bad.snapshot_counters()["process_ipc_rejected"] == 2

    # ISO-27: Secret env vars are NOT forwarded to child process
    leak_check = [
        sys.executable,
        "-c",
        (
            "import json, os, struct, sys; "
            "assert 'CROPVISION_SERVICE_TOKEN' not in os.environ; "
            "body = json.dumps({'status':'NOT_TRAINED','model_version':'none'}).encode(); "
            "sys.stdout.buffer.write(struct.pack('>I', len(body)) + body)"
        ),
    ]
    os.environ["CROPVISION_SERVICE_TOKEN"] = "MUST_NOT_LEAK_TO_CHILD_000000"  # noqa: S105
    try:
        sup_env = ProcessIsolatedInferenceSupervisor(
            max_upload_bytes=1024,
            worker_timeout_seconds=5.0,
            worker_command_override=leak_check,
        )
        assert sup_env.predict(b"").status == "NOT_TRAINED"
    finally:
        os.environ.pop("CROPVISION_SERVICE_TOKEN", None)
