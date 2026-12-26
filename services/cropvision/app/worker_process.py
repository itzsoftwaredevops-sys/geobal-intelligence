"""Bounded subprocess-isolated CropVision inference worker and supervisor (Phase 25E).

Protocol (NO pickle, NO shell, NO secret env forwarding):
  Request (stdin):  4-byte big-endian header_len + JSON header + 4-byte image_len + raw bytes
  Response (stdout): 4-byte big-endian body_len + UTF-8 JSON payload

Note: Process isolation allows hard termination (terminate -> kill -> wait/reap) of a hung or
runaway child process, unlike Python threads. It is NOT a complete OS sandbox or container
boundary; container CPU/memory/PIDs limits and seccomp remain separate defense-in-depth layers.
"""

from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from typing import Any

from ml.inference.engine import InferenceOutput, NotTrainedInferenceBackend
from ml.inference.quality import ImageQualityResult

_MAX_HEADER_BYTES = 4096
_MAX_RESPONSE_BYTES = 65_536
_MIN_ENV_KEYS = ("PATH", "PYTHONPATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LC_ALL", "LANG")


def _read_exact(stream: Any, length: int) -> bytes:
    buf = bytearray()
    while len(buf) < length:
        chunk = stream.read(length - len(buf))
        if not chunk:
            raise EOFError("Truncated IPC frame")
        buf.extend(chunk)
    return bytes(buf)


def _write_frame(stream: Any, payload: bytes) -> None:
    stream.write(struct.pack(">I", len(payload)))
    stream.write(payload)
    stream.flush()


def _serialize_output(out: InferenceOutput) -> bytes:
    quality_dict: dict[str, Any] | None = None
    if out.quality is not None:
        quality_dict = {
            "quality_score": out.quality.quality_score,
            "quality_status": out.quality.quality_status,
            "blur_variance": out.quality.blur_variance,
            "mean_brightness": out.quality.mean_brightness,
            "issues": list(out.quality.issues),
        }
    encoded = json.dumps(
        {
            "status": out.status,
            "model_version": out.model_version,
            "predicted_label": out.predicted_label,
            "confidence": out.confidence,
            "calibrated_probabilities": dict(out.calibrated_probabilities),
            "uncertainty_flags": list(out.uncertainty_flags),
            "latency_ms": out.latency_ms,
            "quality": quality_dict,
            "message": out.message,
        },
        separators=(",", ":"),
    ).encode("utf-8")
    if len(encoded) > _MAX_RESPONSE_BYTES:
        raise ValueError("Worker response exceeds maximum IPC frame size")
    return encoded


def _deserialize_output(raw: bytes) -> InferenceOutput:
    if len(raw) > _MAX_RESPONSE_BYTES:
        raise ValueError("Worker response exceeds maximum IPC frame size")
    parsed = json.loads(raw.decode("utf-8"))
    if not isinstance(parsed, dict) or "status" not in parsed or "model_version" not in parsed:
        raise ValueError("Malformed worker response payload")
    quality: ImageQualityResult | None = None
    q_raw = parsed.get("quality")
    if isinstance(q_raw, dict):
        quality = ImageQualityResult(
            quality_score=float(q_raw.get("quality_score", 0.0)),
            quality_status=str(q_raw.get("quality_status", "POOR_QUALITY_RECAPTURE")),
            blur_variance=float(q_raw.get("blur_variance", 0.0)),
            mean_brightness=float(q_raw.get("mean_brightness", 0.0)),
            issues=[str(i) for i in (q_raw.get("issues") or [])],
        )
    return InferenceOutput(
        status=str(parsed["status"]),
        model_version=str(parsed["model_version"]),
        predicted_label=(
            str(parsed["predicted_label"]) if parsed.get("predicted_label") is not None else None
        ),
        confidence=(
            float(parsed["confidence"]) if parsed.get("confidence") is not None else None
        ),
        calibrated_probabilities={
            str(k): float(v) for k, v in (parsed.get("calibrated_probabilities") or {}).items()
        },
        uncertainty_flags=[str(f) for f in (parsed.get("uncertainty_flags") or [])],
        latency_ms=float(parsed.get("latency_ms", 0.0)),
        quality=quality,
        message=str(parsed.get("message", "")),
    )


def _child_main() -> int:
    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer
    max_upload = int(os.environ.get("CV_WORKER_MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))
    try:
        hdr_len = struct.unpack(">I", _read_exact(stdin, 4))[0]
        if hdr_len > _MAX_HEADER_BYTES:
            return 2
        header = json.loads(_read_exact(stdin, hdr_len).decode("utf-8"))
        if not isinstance(header, dict):
            return 2
        crop_code_raw = header.get("crop_code")
        crop_code = str(crop_code_raw) if isinstance(crop_code_raw, str) else None
        img_len = struct.unpack(">I", _read_exact(stdin, 4))[0]
        if img_len > max_upload:
            return 3
        image_bytes: bytes | None = _read_exact(stdin, img_len) if img_len > 0 else None
        out = NotTrainedInferenceBackend().predict(image_bytes, crop_code=crop_code)
        _write_frame(stdout, _serialize_output(out))
        return 0
    except Exception:  # noqa: BLE001
        return 1


def _resolve_ml_root() -> Path | None:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "ml" / "__init__.py").is_file():
            return parent
    return None


def _minimal_child_env(max_upload_bytes: int) -> dict[str, str]:
    env = {k: os.environ[k] for k in _MIN_ENV_KEYS if k in os.environ}
    ml_root = _resolve_ml_root()
    if ml_root is not None:
        ml_root_str = str(ml_root)
        existing_py = env.get("PYTHONPATH", "")
        parts = [p for p in existing_py.split(os.pathsep) if p] if existing_py else []
        if ml_root_str not in parts:
            parts.insert(0, ml_root_str)
        env["PYTHONPATH"] = os.pathsep.join(parts)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONUNBUFFERED"] = "1"
    env["CV_WORKER_MAX_UPLOAD_BYTES"] = str(max_upload_bytes)
    return env


def _terminate_and_reap(proc: subprocess.Popen[bytes], grace_seconds: float = 0.5) -> None:
    if proc.poll() is not None:
        return
    try:
        proc.terminate()
    except OSError:
        return
    try:
        proc.wait(timeout=max(0.05, grace_seconds))
        return
    except subprocess.TimeoutExpired:
        pass
    with suppress(OSError):
        proc.kill()
    with suppress(subprocess.TimeoutExpired):
        proc.wait(timeout=5.0)


def _close_pipes(proc: subprocess.Popen[bytes]) -> None:
    for pipe in (proc.stdin, proc.stdout, proc.stderr):
        if pipe is not None:
            with suppress(OSError):
                pipe.close()


class ProcessIsolatedInferenceSupervisor:
    """Spawns one bounded, secret-free child worker per request with hard timeout & reaping."""

    def __init__(
        self,
        *,
        max_upload_bytes: int = 10 * 1024 * 1024,
        worker_timeout_seconds: float = 10.0,
        worker_module: str | None = None,
        worker_command_override: list[str] | None = None,
        max_consecutive_failures: int = 5,
        on_event: Callable[[str], None] | None = None,
    ) -> None:
        if max_upload_bytes < 1:
            raise ValueError("max_upload_bytes must be positive")
        if worker_timeout_seconds <= 0:
            raise ValueError("worker_timeout_seconds must be positive")
        self.max_upload_bytes = max_upload_bytes
        self.worker_timeout_seconds = worker_timeout_seconds
        self.worker_module = worker_module
        self.worker_command_override = (
            list(worker_command_override) if worker_command_override else None
        )
        self.max_consecutive_failures = max(1, int(max_consecutive_failures))
        self._on_event = on_event
        self._lock = threading.Lock()
        self._active_procs: set[subprocess.Popen[bytes]] = set()
        self._consecutive_failures = 0
        self._counters: dict[str, int] = {
            "process_started": 0,
            "process_completed": 0,
            "process_crashed": 0,
            "process_terminated": 0,
            "process_reaped": 0,
            "process_ipc_rejected": 0,
            "process_restart_blocked": 0,
        }

    def _inc(self, name: str) -> None:
        with self._lock:
            if name in self._counters:
                self._counters[name] += 1
        if self._on_event is not None:
            self._on_event(name)

    def snapshot_counters(self) -> dict[str, int]:
        with self._lock:
            return {
                **self._counters,
                "active_processes": len(self._active_procs),
                "consecutive_failures": self._consecutive_failures,
            }

    def _build_command(self) -> list[str]:
        if self.worker_command_override is not None:
            return list(self.worker_command_override)
        if self.worker_module is not None:
            return [sys.executable, "-m", self.worker_module]
        return [sys.executable, str(Path(__file__).resolve())]

    def predict(
        self, image_bytes: bytes | None, *, crop_code: str | None = None
    ) -> InferenceOutput:
        start = time.perf_counter()
        raw_img = image_bytes or b""
        if len(raw_img) > self.max_upload_bytes:
            self._inc("process_ipc_rejected")
            raise ValueError(f"IPC input exceeds max_upload_bytes ({self.max_upload_bytes})")

        header = json.dumps(
            {"crop_code": crop_code[:64] if crop_code else None}, separators=(",", ":")
        ).encode("utf-8")
        if len(header) > _MAX_HEADER_BYTES:
            self._inc("process_ipc_rejected")
            raise ValueError("IPC header exceeds maximum size")

        with self._lock:
            if self._consecutive_failures >= self.max_consecutive_failures:
                self._counters["process_restart_blocked"] += 1
                return InferenceOutput(
                    status="MODEL_UNAVAILABLE",
                    model_version="none",
                    uncertainty_flags=["WORKER_RESTART_LIMIT_REACHED"],
                    latency_ms=0.0,
                    message="Inference worker temporarily halted after repeated crashes.",
                )

        request_frame = (
            struct.pack(">I", len(header))
            + header
            + struct.pack(">I", len(raw_img))
            + raw_img
        )

        env = _minimal_child_env(self.max_upload_bytes)
        cmd = self._build_command()
        try:
            proc = subprocess.Popen(  # noqa: S603
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
                close_fds=(os.name != "nt"),
            )
        except OSError as exc:
            self._record_failure()
            raise RuntimeError(
                f"Failed to launch isolated inference worker ({type(exc).__name__})"
            ) from None

        self._inc("process_started")
        with self._lock:
            self._active_procs.add(proc)
        try:
            stdout_data, _stderr_data = proc.communicate(
                input=request_frame,
                timeout=self.worker_timeout_seconds,
            )
            if proc.returncode != 0:
                self._record_failure()
                self._inc("process_crashed")
                return InferenceOutput(
                    status="MODEL_UNAVAILABLE",
                    model_version="none",
                    uncertainty_flags=["WORKER_PROCESS_FAILED"],
                    latency_ms=round((time.perf_counter() - start) * 1000, 2),
                    message="Isolated inference worker exited abnormally.",
                )
            if len(stdout_data) < 4:
                self._record_failure()
                self._inc("process_ipc_rejected")
                return InferenceOutput(
                    status="MODEL_UNAVAILABLE",
                    model_version="none",
                    uncertainty_flags=["WORKER_MALFORMED_RESPONSE"],
                    latency_ms=round((time.perf_counter() - start) * 1000, 2),
                    message="Isolated inference worker returned a truncated response.",
                )
            resp_len = struct.unpack(">I", stdout_data[:4])[0]
            if resp_len > _MAX_RESPONSE_BYTES or len(stdout_data) - 4 != resp_len:
                self._record_failure()
                self._inc("process_ipc_rejected")
                return InferenceOutput(
                    status="MODEL_UNAVAILABLE",
                    model_version="none",
                    uncertainty_flags=["WORKER_MALFORMED_RESPONSE"],
                    latency_ms=round((time.perf_counter() - start) * 1000, 2),
                    message="Isolated inference worker returned an invalid IPC frame.",
                )
            out = _deserialize_output(stdout_data[4 : 4 + resp_len])
            with self._lock:
                self._consecutive_failures = 0
            self._inc("process_completed")
            return out
        except subprocess.TimeoutExpired:
            _terminate_and_reap(proc)
            self._record_failure()
            self._inc("process_terminated")
            return InferenceOutput(
                status="MODEL_UNAVAILABLE",
                model_version="none",
                uncertainty_flags=["WORKER_EXECUTION_TIMEOUT"],
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
                message="Isolated inference worker exceeded execution timeout and was terminated.",
            )
        except (ValueError, json.JSONDecodeError, UnicodeDecodeError):
            self._record_failure()
            self._inc("process_ipc_rejected")
            return InferenceOutput(
                status="MODEL_UNAVAILABLE",
                model_version="none",
                uncertainty_flags=["WORKER_MALFORMED_RESPONSE"],
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
                message="Isolated inference worker returned malformed JSON.",
            )
        finally:
            if proc.poll() is None:
                _terminate_and_reap(proc)
            else:
                with suppress(subprocess.TimeoutExpired):
                    proc.wait(timeout=1.0)
            _close_pipes(proc)
            with self._lock:
                self._active_procs.discard(proc)
            if proc.poll() is not None:
                self._inc("process_reaped")

    def _record_failure(self) -> None:
        with self._lock:
            self._consecutive_failures += 1

    def shutdown(self) -> None:
        with self._lock:
            procs = list(self._active_procs)
        for proc in procs:
            _terminate_and_reap(proc)
            _close_pipes(proc)
            with self._lock:
                self._active_procs.discard(proc)
            if proc.poll() is not None:
                self._inc("process_reaped")


if __name__ == "__main__":
    raise SystemExit(_child_main())
