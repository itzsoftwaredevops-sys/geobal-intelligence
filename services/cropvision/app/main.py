"""FastAPI microservice exposing the replaceable CropVision inference boundary."""

from __future__ import annotations

import asyncio
import concurrent.futures
import hmac
import logging
import math
import os
import re
import threading
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import JSONResponse
from ml.inference.engine import (
    CROPVISION_AUTH_HEADER,
    InferenceBackend,
    InferenceOutput,
    NotTrainedInferenceBackend,
    compare_service_tokens,
    validate_cropvision_service_token,
)
from pydantic import BaseModel, Field
from starlette.types import ASGIApp, Message, Receive, Scope, Send

if __package__:
    from .worker_process import ProcessIsolatedInferenceSupervisor
else:
    import importlib.util as _ilu
    from pathlib import Path as _Path

    _wp_spec = _ilu.spec_from_file_location(
        "_cv_worker_process", _Path(__file__).with_name("worker_process.py")
    )
    assert _wp_spec is not None and _wp_spec.loader is not None
    _wp_mod = _ilu.module_from_spec(_wp_spec)
    _wp_spec.loader.exec_module(_wp_mod)
    ProcessIsolatedInferenceSupervisor = (  # type: ignore[misc]
        _wp_mod.ProcessIsolatedInferenceSupervisor
    )

logger = logging.getLogger("geobal.cropvision")

_AUTH_HEADER_BYTES = CROPVISION_AUTH_HEADER.lower().encode("ascii")
_CONTENT_LENGTH_BYTES = b"content-length"
_PUBLIC_GET_PATHS = frozenset({"/health/live", "/health/ready"})

# Technical representation safety bounds — NOT validated production capacity defaults.
_MAX_IN_FLIGHT_TECHNICAL_BOUND = 64
_MIN_UPLOAD_BYTES = 1024
_MAX_UPLOAD_BYTES_TECHNICAL_BOUND = 50 * 1024 * 1024
_DEFAULT_MAX_UPLOAD_BYTES = 10 * 1024 * 1024
_MAX_MULTIPART_OVERHEAD_BOUND = 1024 * 1024
_MAX_EXECUTION_TIMEOUT_SECONDS = 120.0
_MAX_SHUTDOWN_DRAIN_SECONDS = 60.0
_PERMIT_STATE_KEY = "geobal_inference_permit"
_CANONICAL_FLOAT_RE = re.compile(r"^(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$")


class _BodyTooLargeError(Exception):
    """Internal signal raised when streamed request bytes exceed the configured cap."""


class _CropVisionResourceConfig:
    """Immutable resource-protection config with NO unvalidated production capacity defaults."""

    __slots__ = (
        "max_in_flight",
        "max_upload_bytes",
        "max_request_body_bytes",
        "execution_timeout_seconds",
        "shutdown_drain_seconds",
        "configured",
        "config_error",
    )

    def __init__(
        self,
        *,
        max_in_flight: int | None,
        max_upload_bytes: int,
        max_request_body_bytes: int | None,
        execution_timeout_seconds: float | None,
        shutdown_drain_seconds: float,
        configured: bool,
        config_error: str | None = None,
    ) -> None:
        self.max_in_flight = max_in_flight
        self.max_upload_bytes = max_upload_bytes
        self.max_request_body_bytes = max_request_body_bytes
        self.execution_timeout_seconds = execution_timeout_seconds
        self.shutdown_drain_seconds = shutdown_drain_seconds
        self.configured = configured
        self.config_error = config_error

    def __repr__(self) -> str:
        return (
            f"_CropVisionResourceConfig(configured={self.configured}, "
            f"config_error={self.config_error!r})"
        )


def _parse_strict_int(raw: object) -> int | None:
    if raw is None or isinstance(raw, (bool, float)):
        return None
    if isinstance(raw, int):
        return raw
    if isinstance(raw, str):
        stripped = raw.strip()
        if not stripped or not stripped.isascii() or not stripped.isdigit() or stripped[0] == "0":
            return None
        return int(stripped, 10)
    return None


def _parse_strict_float(raw: object) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        val = float(raw)
        return val if math.isfinite(val) else None
    if isinstance(raw, str):
        stripped = raw.strip()
        if not stripped or not _CANONICAL_FLOAT_RE.match(stripped):
            return None
        try:
            val = float(stripped)
        except ValueError:
            return None
        return val if math.isfinite(val) else None
    return None


def _resolve_resource_config(
    *,
    max_in_flight: int | None,
    max_upload_bytes: int | None,
    max_request_body_bytes: int | None,
    execution_timeout_seconds: float | None,
    shutdown_drain_seconds: float | None,
) -> _CropVisionResourceConfig:
    raw_upload: object = (
        os.environ.get("CROPVISION_MAX_UPLOAD_BYTES")
        if max_upload_bytes is None
        else max_upload_bytes
    )
    if raw_upload is None or raw_upload == "":
        upload_limit = _DEFAULT_MAX_UPLOAD_BYTES
    else:
        parsed_upload = _parse_strict_int(raw_upload)
        if (
            parsed_upload is None
            or parsed_upload < _MIN_UPLOAD_BYTES
            or parsed_upload > _MAX_UPLOAD_BYTES_TECHNICAL_BOUND
        ):
            return _CropVisionResourceConfig(
                max_in_flight=None,
                max_upload_bytes=_DEFAULT_MAX_UPLOAD_BYTES,
                max_request_body_bytes=None,
                execution_timeout_seconds=None,
                shutdown_drain_seconds=0.0,
                configured=False,
                config_error="max_upload_bytes_invalid",
            )
        upload_limit = parsed_upload

    raw_in_flight: object = (
        os.environ.get("CROPVISION_MAX_IN_FLIGHT") if max_in_flight is None else max_in_flight
    )
    if raw_in_flight is None or raw_in_flight == "":
        return _CropVisionResourceConfig(
            max_in_flight=None,
            max_upload_bytes=upload_limit,
            max_request_body_bytes=None,
            execution_timeout_seconds=None,
            shutdown_drain_seconds=0.0,
            configured=False,
            config_error="max_in_flight_missing",
        )
    parsed_in_flight = _parse_strict_int(raw_in_flight)
    if (
        parsed_in_flight is None
        or parsed_in_flight < 1
        or parsed_in_flight > _MAX_IN_FLIGHT_TECHNICAL_BOUND
    ):
        return _CropVisionResourceConfig(
            max_in_flight=None,
            max_upload_bytes=upload_limit,
            max_request_body_bytes=None,
            execution_timeout_seconds=None,
            shutdown_drain_seconds=0.0,
            configured=False,
            config_error="max_in_flight_invalid",
        )

    raw_body_limit: object = (
        os.environ.get("CROPVISION_MAX_REQUEST_BODY_BYTES")
        if max_request_body_bytes is None
        else max_request_body_bytes
    )
    if raw_body_limit is None or raw_body_limit == "":
        return _CropVisionResourceConfig(
            max_in_flight=parsed_in_flight,
            max_upload_bytes=upload_limit,
            max_request_body_bytes=None,
            execution_timeout_seconds=None,
            shutdown_drain_seconds=0.0,
            configured=False,
            config_error="max_request_body_bytes_missing",
        )
    parsed_body_limit = _parse_strict_int(raw_body_limit)
    if (
        parsed_body_limit is None
        or parsed_body_limit < upload_limit
        or parsed_body_limit > upload_limit + _MAX_MULTIPART_OVERHEAD_BOUND
    ):
        return _CropVisionResourceConfig(
            max_in_flight=parsed_in_flight,
            max_upload_bytes=upload_limit,
            max_request_body_bytes=None,
            execution_timeout_seconds=None,
            shutdown_drain_seconds=0.0,
            configured=False,
            config_error="max_request_body_bytes_invalid",
        )

    raw_exec_timeout: object = (
        os.environ.get("CROPVISION_EXECUTION_TIMEOUT_SECONDS")
        if execution_timeout_seconds is None
        else execution_timeout_seconds
    )
    parsed_exec_timeout: float | None = None
    if raw_exec_timeout is not None and raw_exec_timeout != "":
        val = _parse_strict_float(raw_exec_timeout)
        if val is None or val <= 0.0 or val > _MAX_EXECUTION_TIMEOUT_SECONDS:
            return _CropVisionResourceConfig(
                max_in_flight=parsed_in_flight,
                max_upload_bytes=upload_limit,
                max_request_body_bytes=parsed_body_limit,
                execution_timeout_seconds=None,
                shutdown_drain_seconds=0.0,
                configured=False,
                config_error="execution_timeout_invalid",
            )
        parsed_exec_timeout = val

    raw_drain: object = (
        os.environ.get("CROPVISION_SHUTDOWN_DRAIN_SECONDS")
        if shutdown_drain_seconds is None
        else shutdown_drain_seconds
    )
    parsed_drain = 0.0
    if raw_drain is not None and raw_drain != "":
        dval = _parse_strict_float(raw_drain)
        if dval is None or dval < 0.0 or dval > _MAX_SHUTDOWN_DRAIN_SECONDS:
            return _CropVisionResourceConfig(
                max_in_flight=parsed_in_flight,
                max_upload_bytes=upload_limit,
                max_request_body_bytes=parsed_body_limit,
                execution_timeout_seconds=parsed_exec_timeout,
                shutdown_drain_seconds=0.0,
                configured=False,
                config_error="shutdown_drain_invalid",
            )
        parsed_drain = dval

    return _CropVisionResourceConfig(
        max_in_flight=parsed_in_flight,
        max_upload_bytes=upload_limit,
        max_request_body_bytes=parsed_body_limit,
        execution_timeout_seconds=parsed_exec_timeout,
        shutdown_drain_seconds=parsed_drain,
        configured=True,
        config_error=None,
    )


class _InferencePermit:
    """Idempotent single-release permit token owned by middleware until transferred to worker."""

    __slots__ = ("_lock", "_released", "_transferred", "_on_release")

    def __init__(self, on_release: Callable[[], None]) -> None:
        self._lock = threading.Lock()
        self._released = False
        self._transferred = False
        self._on_release = on_release

    @property
    def transferred_to_worker(self) -> bool:
        with self._lock:
            return self._transferred

    @property
    def released(self) -> bool:
        with self._lock:
            return self._released

    def transfer_to_worker(self) -> None:
        with self._lock:
            self._transferred = True

    def release(self) -> None:
        with self._lock:
            if self._released:
                return
            self._released = True
        self._on_release()


class _CropVisionAdmissionController:
    """Immediate bounded concurrency gate with dedicated thread-pool offloading (no wait queue)."""

    def __init__(self, resource_config: _CropVisionResourceConfig) -> None:
        self.resource_config = resource_config
        self._lock = threading.Lock()
        self._active = 0
        self._active_workers = 0
        self._shutting_down = False
        self._active_futures: set[concurrent.futures.Future[Any]] = set()
        self._counters: dict[str, int] = {
            "admitted": 0,
            "auth_rejected": 0,
            "rejected_capacity": 0,
            "rejected_shutdown": 0,
            "rejected_unconfigured": 0,
            "rejected_body_too_large": 0,
            "rejected_invalid_content_length": 0,
            "completed": 0,
            "failed": 0,
            "timed_out": 0,
            "cancelled": 0,
            "late_completions": 0,
            "permits_released": 0,
        }
        self._executor: concurrent.futures.ThreadPoolExecutor | None = (
            concurrent.futures.ThreadPoolExecutor(
                max_workers=resource_config.max_in_flight,
                thread_name_prefix="cropvision-infer",
            )
            if resource_config.configured and resource_config.max_in_flight is not None
            else None
        )

    @property
    def active(self) -> int:
        with self._lock:
            return self._active

    @property
    def shutting_down(self) -> bool:
        with self._lock:
            return self._shutting_down

    def snapshot_counters(self) -> dict[str, int]:
        with self._lock:
            return {
                **self._counters,
                "active": self._active,
                "active_workers": self._active_workers,
            }

    def record(self, counter_name: str) -> None:
        try:
            with self._lock:
                if counter_name in self._counters:
                    self._counters[counter_name] += 1
        except Exception:  # noqa: BLE001
            # Observability errors must never affect authentication or admission control.
            return

    def _release_slot(self) -> None:
        with self._lock:
            if self._active > 0:
                self._active -= 1
            self._counters["permits_released"] += 1

    def try_acquire(self) -> tuple[_InferencePermit | None, str]:
        if not self.resource_config.configured or self.resource_config.max_in_flight is None:
            self.record("rejected_unconfigured")
            return None, "unconfigured"
        with self._lock:
            if self._shutting_down:
                self._counters["rejected_shutdown"] += 1
                return None, "shutting_down"
            if self._active >= self.resource_config.max_in_flight:
                self._counters["rejected_capacity"] += 1
                return None, "at_capacity"
            self._active += 1
            self._counters["admitted"] += 1
        return _InferencePermit(self._release_slot), "admitted"

    def submit_work(
        self,
        permit: _InferencePermit,
        fn: Callable[..., InferenceOutput],
        *args: Any,
        **kwargs: Any,
    ) -> concurrent.futures.Future[InferenceOutput]:
        with self._lock:
            executor = self._executor
            shutting_down = self._shutting_down
        if executor is None or shutting_down:
            permit.release()
            raise RuntimeError("Inference executor is not available.")
        permit.transfer_to_worker()

        def _worker_runner() -> InferenceOutput:
            with self._lock:
                self._active_workers += 1
            try:
                out = fn(*args, **kwargs)
                self.record("completed")
                return out
            except Exception:
                self.record("failed")
                raise
            finally:
                with self._lock:
                    if self._active_workers > 0:
                        self._active_workers -= 1
                # Mandatory invariant: permit stays occupied until actual worker exits.
                permit.release()

        try:
            future: concurrent.futures.Future[InferenceOutput] = executor.submit(_worker_runner)
        except Exception:
            permit.release()
            raise

        with self._lock:
            self._active_futures.add(future)

        def _on_future_done(done_fut: concurrent.futures.Future[Any]) -> None:
            with self._lock:
                self._active_futures.discard(done_fut)
            # If the queued future was cancelled before worker startup, _worker_runner never
            # ran; release the idempotent single-release permit here.
            if done_fut.cancelled():
                permit.release()

        future.add_done_callback(_on_future_done)
        return future

    def begin_shutdown(self) -> None:
        with self._lock:
            self._shutting_down = True

    async def drain(self) -> None:
        self.begin_shutdown()
        with self._lock:
            pending = list(self._active_futures)
        if pending and self.resource_config.shutdown_drain_seconds > 0:
            wrapped = [asyncio.shield(asyncio.wrap_future(f)) for f in pending]
            try:
                await asyncio.wait_for(
                    asyncio.gather(*wrapped, return_exceptions=True),
                    timeout=self.resource_config.shutdown_drain_seconds,
                )
            except TimeoutError:
                logger.warning(
                    "cropvision_shutdown_drain_timeout",
                    extra={"extra_fields": {"active_remaining": self.active}},
                )
        if self._executor is not None:
            # Never prematurely release active permits; workers release them on exit.
            self._executor.shutdown(wait=False, cancel_futures=True)


class _CropVisionAuthConfig:
    """Immutable, secret-safe CropVision service authentication configuration."""

    __slots__ = ("active_bytes", "previous_bytes", "configured", "config_error")

    def __init__(
        self,
        *,
        active_bytes: bytes | None,
        previous_bytes: bytes | None,
        configured: bool,
        config_error: str | None = None,
    ) -> None:
        self.active_bytes = active_bytes
        self.previous_bytes = previous_bytes
        self.configured = configured
        self.config_error = config_error

    def __repr__(self) -> str:
        return (
            f"_CropVisionAuthConfig(configured={self.configured}, "
            f"has_previous={self.previous_bytes is not None}, "
            f"config_error={self.config_error!r})"
        )


def _resolve_auth_config(
    service_token: str | None,
    previous_service_token: str | None,
) -> _CropVisionAuthConfig:
    active_raw = (
        os.environ.get("CROPVISION_SERVICE_TOKEN") if service_token is None else service_token
    )
    previous_raw = (
        os.environ.get("CROPVISION_SERVICE_PREVIOUS_TOKEN")
        if previous_service_token is None
        else previous_service_token
    )

    if not active_raw:
        return _CropVisionAuthConfig(
            active_bytes=None,
            previous_bytes=None,
            configured=False,
            config_error="active_credential_missing",
        )

    try:
        active_bytes = validate_cropvision_service_token(active_raw)
    except ValueError:
        return _CropVisionAuthConfig(
            active_bytes=None,
            previous_bytes=None,
            configured=False,
            config_error="active_credential_invalid",
        )

    previous_bytes: bytes | None = None
    if previous_raw is not None and previous_raw != "":
        try:
            previous_bytes = validate_cropvision_service_token(previous_raw)
        except ValueError:
            return _CropVisionAuthConfig(
                active_bytes=None,
                previous_bytes=None,
                configured=False,
                config_error="previous_credential_invalid",
            )
        if hmac.compare_digest(active_bytes, previous_bytes):
            return _CropVisionAuthConfig(
                active_bytes=None,
                previous_bytes=None,
                configured=False,
                config_error="duplicate_rotation_credential",
            )

    return _CropVisionAuthConfig(
        active_bytes=active_bytes,
        previous_bytes=previous_bytes,
        configured=True,
        config_error=None,
    )


async def _send_json_error(
    send: Send,
    status_code: int,
    detail: str,
    *,
    error_code: str | None = None,
) -> None:
    payload: dict[str, str] = {"detail": detail}
    if error_code is not None:
        payload["error_code"] = error_code
    body = JSONResponse(
        status_code=status_code,
        content=payload,
        headers={"Cache-Control": "no-store"},
    )
    start_message: Message = {
        "type": "http.response.start",
        "status": status_code,
        "headers": body.raw_headers,
    }
    await send(start_message)
    await send({"type": "http.response.body", "body": body.body})


class _CropVisionAuthMiddleware:
    """Pure ASGI pre-body authentication boundary protecting CropVision by default."""

    def __init__(
        self,
        app: ASGIApp,
        auth_config: _CropVisionAuthConfig,
        admission: _CropVisionAdmissionController | None = None,
    ) -> None:
        self.app = app
        self.auth_config = auth_config
        self.admission = admission

    def _record_auth_rejection(self) -> None:
        if self.admission is not None:
            self.admission.record("auth_rejected")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "")
        path = scope.get("path", "")
        root_path = scope.get("root_path", "")
        raw_path = scope.get("raw_path")

        if (
            method == "GET"
            and root_path == ""
            and path in _PUBLIC_GET_PATHS
            and (raw_path is None or raw_path == path.encode("ascii"))
        ):
            await self.app(scope, receive, send)
            return

        if not self.auth_config.configured or self.auth_config.active_bytes is None:
            self._record_auth_rejection()
            logger.warning(
                "cropvision_auth_rejected",
                extra={"extra_fields": {"reason": "auth_not_configured", "status_code": 503}},
            )
            await _send_json_error(
                send,
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "Service authentication is not configured.",
                error_code="INFERENCE_NOT_CONFIGURED",
            )
            return

        matched_headers = [
            value
            for name, value in scope.get("headers", ())
            if name.lower() == _AUTH_HEADER_BYTES
        ]
        if len(matched_headers) == 0:
            self._record_auth_rejection()
            logger.warning(
                "cropvision_auth_rejected",
                extra={"extra_fields": {"reason": "missing_credential", "status_code": 401}},
            )
            await _send_json_error(send, status.HTTP_401_UNAUTHORIZED, "Unauthorized.")
            return
        if len(matched_headers) > 1:
            self._record_auth_rejection()
            logger.warning(
                "cropvision_auth_rejected",
                extra={
                    "extra_fields": {
                        "reason": "duplicate_credential_header",
                        "status_code": 401,
                    }
                },
            )
            await _send_json_error(send, status.HTTP_401_UNAUTHORIZED, "Unauthorized.")
            return

        try:
            supplied_str = matched_headers[0].decode("ascii")
            supplied_bytes = validate_cropvision_service_token(supplied_str)
        except (UnicodeDecodeError, ValueError):
            self._record_auth_rejection()
            logger.warning(
                "cropvision_auth_rejected",
                extra={"extra_fields": {"reason": "malformed_credential", "status_code": 401}},
            )
            await _send_json_error(send, status.HTTP_401_UNAUTHORIZED, "Unauthorized.")
            return

        if not compare_service_tokens(
            supplied_bytes,
            self.auth_config.active_bytes,
            self.auth_config.previous_bytes,
        ):
            self._record_auth_rejection()
            logger.warning(
                "cropvision_auth_rejected",
                extra={"extra_fields": {"reason": "invalid_credential", "status_code": 401}},
            )
            await _send_json_error(send, status.HTTP_401_UNAUTHORIZED, "Unauthorized.")
            return

        await self.app(scope, receive, send)


class _CropVisionAdmissionMiddleware:
    """Pure ASGI post-auth, pre-body bounded admission & streaming request-body guard."""

    def __init__(
        self,
        app: ASGIApp,
        admission: _CropVisionAdmissionController,
    ) -> None:
        self.app = app
        self.admission = admission

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "")
        path = scope.get("path", "")
        root_path = scope.get("root_path", "")
        raw_path = scope.get("raw_path")

        if (
            method == "GET"
            and root_path == ""
            and path in _PUBLIC_GET_PATHS
            and (raw_path is None or raw_path == path.encode("ascii"))
        ):
            await self.app(scope, receive, send)
            return

        cfg = self.admission.resource_config
        if not cfg.configured or cfg.max_request_body_bytes is None:
            self.admission.record("rejected_unconfigured")
            logger.warning(
                "cropvision_admission_rejected",
                extra={"extra_fields": {"reason": "unconfigured", "status_code": 503}},
            )
            await _send_json_error(
                send,
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "Inference resource protection is not configured.",
                error_code="INFERENCE_NOT_CONFIGURED",
            )
            return

        if self.admission.shutting_down:
            self.admission.record("rejected_shutdown")
            logger.info(
                "cropvision_admission_rejected",
                extra={"extra_fields": {"reason": "shutting_down", "status_code": 503}},
            )
            await _send_json_error(
                send,
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "Inference service is shutting down.",
                error_code="INFERENCE_SHUTTING_DOWN",
            )
            return

        # Strict Content-Length validation strictly BEFORE permit acquisition & body read.
        cl_headers = [
            value
            for name, value in scope.get("headers", ())
            if name.lower() == _CONTENT_LENGTH_BYTES
        ]
        if len(cl_headers) > 1:
            self.admission.record("rejected_invalid_content_length")
            await _send_json_error(
                send,
                status.HTTP_400_BAD_REQUEST,
                "Invalid Content-Length header.",
            )
            return
        if len(cl_headers) == 1:
            try:
                raw_cl = cl_headers[0].decode("ascii").strip()
            except UnicodeDecodeError:
                self.admission.record("rejected_invalid_content_length")
                await _send_json_error(
                    send,
                    status.HTTP_400_BAD_REQUEST,
                    "Invalid Content-Length header.",
                )
                return
            if not raw_cl or not raw_cl.isascii() or not raw_cl.isdigit():
                self.admission.record("rejected_invalid_content_length")
                await _send_json_error(
                    send,
                    status.HTTP_400_BAD_REQUEST,
                    "Invalid Content-Length header.",
                )
                return
            if int(raw_cl, 10) > cfg.max_request_body_bytes:
                self.admission.record("rejected_body_too_large")
                await _send_json_error(
                    send,
                    status.HTTP_413_CONTENT_TOO_LARGE,
                    f"Request body exceeds maximum allowed size ({cfg.max_request_body_bytes} "
                    "bytes).",
                )
                return

        permit, acquire_reason = self.admission.try_acquire()
        if permit is None:
            if acquire_reason == "shutting_down":
                detail = "Inference service is shutting down."
                err_code = "INFERENCE_SHUTTING_DOWN"
            else:
                detail = "Inference service is at capacity."
                err_code = "INFERENCE_OVERLOADED"
            logger.info(
                "cropvision_admission_rejected",
                extra={"extra_fields": {"reason": acquire_reason, "status_code": 503}},
            )
            await _send_json_error(
                send, status.HTTP_503_SERVICE_UNAVAILABLE, detail, error_code=err_code
            )
            return

        state = scope.setdefault("state", {})
        state[_PERMIT_STATE_KEY] = permit

        bytes_received = 0
        body_limit = cfg.max_request_body_bytes
        response_started = False
        body_too_large = False
        suppress_body = False

        async def _bounded_receive() -> Message:
            nonlocal bytes_received, body_too_large
            message = await receive()
            if message.get("type") == "http.request":
                chunk = message.get("body", b"")
                bytes_received += len(chunk)
                if bytes_received > body_limit:
                    body_too_large = True
                    self.admission.record("rejected_body_too_large")
                    raise _BodyTooLargeError
            return message

        async def _tracking_send(message: Message) -> None:
            nonlocal response_started, suppress_body
            if body_too_large and not response_started:
                # Starlette's multipart parser converts arbitrary body-stream exceptions into 400;
                # preserve authoritative 413 semantics when our streaming byte limit tripped.
                response_started = True
                suppress_body = True
                await _send_json_error(
                    send,
                    status.HTTP_413_CONTENT_TOO_LARGE,
                    f"Request body exceeds maximum allowed size ({body_limit} bytes).",
                )
                return
            if suppress_body:
                return
            if message.get("type") == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, _bounded_receive, _tracking_send)
        except _BodyTooLargeError:
            if not response_started:
                await _send_json_error(
                    send,
                    status.HTTP_413_CONTENT_TOO_LARGE,
                    f"Request body exceeds maximum allowed size ({body_limit} bytes).",
                )
        finally:
            if not permit.transferred_to_worker:
                permit.release()


class CropVisionInferResponse(BaseModel):
    status: str
    model_version: str
    predicted_label: str | None = None
    confidence: float | None = None
    calibrated_probabilities: dict[str, float] = Field(default_factory=dict)
    uncertainty_flags: list[str] = Field(default_factory=list)
    latency_ms: float = 0.0
    quality_score: float | None = None
    quality_status: str | None = None
    quality_issues: list[str] = Field(default_factory=list)
    message: str


def create_cropvision_app(
    backend: InferenceBackend | None = None,
    *,
    service_token: str | None = None,
    previous_service_token: str | None = None,
    max_in_flight: int | None = None,
    max_upload_bytes: int | None = None,
    max_request_body_bytes: int | None = None,
    execution_timeout_seconds: float | None = None,
    shutdown_drain_seconds: float | None = None,
    execution_mode: Literal["process", "thread"] | None = None,
) -> FastAPI:
    auth_config = _resolve_auth_config(service_token, previous_service_token)
    resource_config = _resolve_resource_config(
        max_in_flight=max_in_flight,
        max_upload_bytes=max_upload_bytes,
        max_request_body_bytes=max_request_body_bytes,
        execution_timeout_seconds=execution_timeout_seconds,
        shutdown_drain_seconds=shutdown_drain_seconds,
    )
    raw_mode = (execution_mode or os.environ.get("CROPVISION_EXECUTION_MODE", "")).strip().lower()
    if raw_mode not in {"", "process", "thread"}:
        resource_config = _CropVisionResourceConfig(
            max_in_flight=None,
            max_upload_bytes=resource_config.max_upload_bytes,
            max_request_body_bytes=None,
            execution_timeout_seconds=None,
            shutdown_drain_seconds=0.0,
            configured=False,
            config_error="execution_mode_invalid",
        )
    effective_mode: Literal["process", "thread"] = (
        "process"
        if (raw_mode == "process" or (raw_mode == "" and backend is None))
        else "thread"
    )
    process_supervisor: ProcessIsolatedInferenceSupervisor | None = None
    active_backend: InferenceBackend
    if backend is not None:
        active_backend = backend
    elif effective_mode == "process":
        process_supervisor = ProcessIsolatedInferenceSupervisor(
            max_upload_bytes=resource_config.max_upload_bytes,
            worker_timeout_seconds=resource_config.execution_timeout_seconds or 15.0,
        )
        active_backend = process_supervisor
    else:
        active_backend = NotTrainedInferenceBackend()

    admission = _CropVisionAdmissionController(resource_config)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        logger.info(
            "GEOBAL CropVision starting",
            extra={
                "extra_fields": {
                    "auth_configured": auth_config.configured,
                    "admission_configured": resource_config.configured,
                    "execution_mode": effective_mode,
                }
            },
        )
        yield
        await admission.drain()
        if process_supervisor is not None:
            process_supervisor.shutdown()
        logger.info("GEOBAL CropVision stopped")

    app = FastAPI(
        title="GEOBAL CropVision Inference Service",
        version="0.4.0a1",
        redirect_slashes=False,
        lifespan=lifespan,
    )
    app.state.inference_backend = active_backend
    app.state.execution_mode = effective_mode
    app.state.process_supervisor = process_supervisor
    app.state.auth_config = auth_config
    app.state.resource_config = resource_config
    app.state.admission = admission

    # Starlette runs middleware in LIFO registration order: auth MUST execute outermost
    # (before admission and before any request-body read).
    app.add_middleware(_CropVisionAdmissionMiddleware, admission=admission)
    app.add_middleware(_CropVisionAuthMiddleware, auth_config=auth_config, admission=admission)

    @app.get("/health/live")
    def health_live() -> dict[str, str]:
        return {
            "status": "ok",
            "service": "geobal-cropvision",
            "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        }

    @app.get("/health/ready")
    def health_ready() -> JSONResponse:
        is_not_trained = isinstance(
            app.state.inference_backend,
            (NotTrainedInferenceBackend, ProcessIsolatedInferenceSupervisor),
        )
        timestamp = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        ready_ok = (
            app.state.auth_config.configured
            and app.state.resource_config.configured
            and not app.state.admission.shutting_down
        )
        if not ready_ok:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={
                    "status": "unhealthy",
                    "service": "geobal-cropvision",
                    "auth_configured": bool(app.state.auth_config.configured),
                    "admission_configured": bool(app.state.resource_config.configured),
                    "model_loaded": False,
                    "default_status": "NOT_TRAINED",
                    "timestamp": timestamp,
                },
                headers={"Cache-Control": "no-store"},
            )
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={
                "status": "healthy",
                "service": "geobal-cropvision",
                "auth_configured": True,
                "admission_configured": True,
                "model_loaded": not is_not_trained,
                "default_status": "NOT_TRAINED" if is_not_trained else "READY",
                "timestamp": timestamp,
            },
        )

    @app.post("/v1/infer", response_model=CropVisionInferResponse)
    async def infer(
        request: Request,
        crop_code: Annotated[str | None, Form()] = None,
        file: Annotated[UploadFile | None, File()] = None,
    ) -> CropVisionInferResponse:
        cfg = app.state.resource_config
        max_upload_bytes_cfg = cfg.max_upload_bytes
        raw = await file.read(max_upload_bytes_cfg + 1) if file is not None else None
        if raw is not None and len(raw) > max_upload_bytes_cfg:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"Image exceeds maximum allowed size ({max_upload_bytes_cfg} bytes).",
            )

        permit: _InferencePermit | None = getattr(request.state, _PERMIT_STATE_KEY, None)
        if permit is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Inference admission unavailable.",
            )

        def _on_late_done(_done_fut: concurrent.futures.Future[Any]) -> None:
            app.state.admission.record("late_completions")

        fut = app.state.admission.submit_work(
            permit,
            app.state.inference_backend.predict,
            raw,
            crop_code=crop_code,
        )
        wrapped_fut = asyncio.wrap_future(fut)
        try:
            if cfg.execution_timeout_seconds is not None:
                out = await asyncio.wait_for(
                    asyncio.shield(wrapped_fut),
                    timeout=cfg.execution_timeout_seconds,
                )
            else:
                out = await asyncio.shield(wrapped_fut)
        except TimeoutError as exc:
            app.state.admission.record("timed_out")
            fut.add_done_callback(_on_late_done)
            logger.warning(
                "cropvision_inference_timeout",
                extra={"extra_fields": {"status_code": 504}},
            )
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Inference execution timed out.",
                headers={"Cache-Control": "no-store"},
            ) from exc
        except asyncio.CancelledError:
            app.state.admission.record("cancelled")
            fut.add_done_callback(_on_late_done)
            logger.info("cropvision_inference_cancelled")
            raise

        return CropVisionInferResponse(
            status=out.status,
            model_version=out.model_version,
            predicted_label=out.predicted_label,
            confidence=out.confidence,
            calibrated_probabilities=out.calibrated_probabilities,
            uncertainty_flags=out.uncertainty_flags,
            latency_ms=out.latency_ms,
            quality_score=out.quality.quality_score if out.quality else None,
            quality_status=out.quality.quality_status if out.quality else None,
            quality_issues=out.quality.issues if out.quality else [],
            message=out.message,
        )

    return app


app = create_cropvision_app()
