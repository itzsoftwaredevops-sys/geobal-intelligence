"""Deterministic tests for CropVision bounded admission, streaming limits, and offload."""

from __future__ import annotations

import asyncio
import io
import logging
import threading
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from ml.inference.engine import InferenceOutput, NotTrainedInferenceBackend
from PIL import Image
from services.cropvision.app.main import _InferencePermit, create_cropvision_app

_AUTH_HDR = "X-CropVision-Service-Token"
_ACTIVE_TOK = "cv-synth-adm-active-" + ("a" * 24)
_PREV_TOK = "cv-synth-adm-prev---" + ("p" * 24)
_BODY_LIMIT = 10 * 1024 * 1024 + 65536


def _make_png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(34, 139, 34)).save(buf, format="PNG")
    return buf.getvalue()


class _GatedBackend(NotTrainedInferenceBackend):
    def __init__(self) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()
        self.worker_thread_ids: list[int] = []
        self.calls = 0
        self.should_raise: Exception | None = None
        self._lock = threading.Lock()

    def predict(
        self, image_bytes: bytes | None, *, crop_code: str | None = None
    ) -> InferenceOutput:
        with self._lock:
            self.calls += 1
            self.worker_thread_ids.append(threading.get_ident())
        self.entered.set()
        self.release.wait(timeout=5.0)
        if self.should_raise is not None:
            raise self.should_raise
        return super().predict(image_bytes, crop_code=crop_code)


async def _raw_asgi_call(
    asgi_app: Any,
    *,
    method: str = "POST",
    path: str = "/v1/infer",
    headers: list[tuple[bytes, bytes]] | None = None,
    chunks: list[bytes] | None = None,
) -> tuple[int, bytes, int]:
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "root_path": "",
        "headers": headers or [],
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 8001),
    }
    sent_chunks = list(chunks) if chunks is not None else [b""]
    receive_calls = 0

    async def _receive() -> dict[str, Any]:
        nonlocal receive_calls
        receive_calls += 1
        if sent_chunks:
            body = sent_chunks.pop(0)
            return {"type": "http.request", "body": body, "more_body": bool(sent_chunks)}
        return {"type": "http.disconnect"}

    status_code = 0
    body_parts: list[bytes] = []

    async def _send(msg: dict[str, Any]) -> None:
        nonlocal status_code
        if msg["type"] == "http.response.start":
            status_code = msg["status"]
        elif msg["type"] == "http.response.body":
            body_parts.append(msg.get("body", b""))

    await asgi_app(scope, _receive, _send)
    return status_code, b"".join(body_parts), receive_calls


def test_cvp01_to_cvp06_auth_precedes_admission_and_rotation_shares_pool() -> None:
    """CVP-01..CVP-06, CVP-28, CVP-29."""
    backend = _GatedBackend()
    app = create_cropvision_app(
        backend=backend,
        service_token=_ACTIVE_TOK,
        previous_service_token=_PREV_TOK,
        max_in_flight=1,
        max_request_body_bytes=_BODY_LIMIT,
    )

    # Pre-body unauthenticated call never invokes receive() or consumes permit
    st, body, rc = asyncio.run(
        _raw_asgi_call(
            app,
            headers=[(b"content-length", b"999999999")],
        )
    )
    assert st == 401 and rc == 0
    assert _ACTIVE_TOK not in body.decode()
    assert app.state.admission.active == 0

    async def _run() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://cv.local",
        ) as client:
            # Start 1 active request using active token
            t1 = asyncio.create_task(
                client.post(
                    "/v1/infer",
                    headers={_AUTH_HDR: _ACTIVE_TOK},
                    files={"file": ("leaf.png", _make_png(), "image/png")},
                )
            )
            assert await asyncio.to_thread(backend.entered.wait, 2.0)

            # Unauthenticated call while saturated MUST still return 401 (auth before admission)
            r_unauth = await client.post("/v1/infer")
            assert r_unauth.status_code == 401

            # Duplicate auth header MUST return 401
            st_dup, _, rc_dup = await _raw_asgi_call(
                app,
                headers=[
                    (b"x-cropvision-service-token", _ACTIVE_TOK.encode("ascii")),
                    (b"x-cropvision-service-token", _ACTIVE_TOK.encode("ascii")),
                ],
            )
            assert st_dup == 401 and rc_dup == 0

            # Previous rotation token hits the SAME admission pool -> 503
            r_prev = await client.post("/v1/infer", headers={_AUTH_HDR: _PREV_TOK})
            assert r_prev.status_code == 503
            assert r_prev.headers.get("cache-control") == "no-store"

            # CVP-27: health endpoints remain exempt and responsive while blocked
            assert (await client.get("/health/live")).status_code == 200
            assert (await client.get("/health/ready")).status_code == 200

            backend.release.set()
            r1 = await t1
            assert r1.status_code == 200
            assert r1.json()["status"] == "NOT_TRAINED"

    asyncio.run(_run())
    assert app.state.admission.active == 0


def test_cvp07_to_cvp15_concurrency_timeout_cancellation_and_no_double_release(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """CVP-07..CVP-15, CVP-26: worker-owned permit retained on cancel/timeout."""
    # CVP-14: single-release guard never decrements twice
    releases = 0

    def _on_rel() -> None:
        nonlocal releases
        releases += 1

    permit = _InferencePermit(_on_rel)
    permit.release()
    permit.release()
    assert releases == 1

    # CVP-12/13/26: offloaded off event loop, permit retained on timeout & cancellation
    backend = _GatedBackend()
    loop_thread_id: list[int] = []
    app = create_cropvision_app(
        backend=backend,
        service_token=_ACTIVE_TOK,
        max_in_flight=1,
        max_request_body_bytes=_BODY_LIMIT,
        execution_timeout_seconds=0.1,
    )
    caplog.set_level(logging.WARNING)

    async def _run() -> None:
        loop_thread_id.append(threading.get_ident())
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://cv.local",
        ) as client:
            r_timeout = await client.post(
                "/v1/infer",
                headers={_AUTH_HDR: _ACTIVE_TOK},
                files={"file": ("leaf.png", _make_png(), "image/png")},
            )
            assert r_timeout.status_code == 504
            # Mandatory invariant: permit MUST remain occupied while worker is still blocked!
            assert app.state.admission.active == 1
            assert backend.worker_thread_ids[0] != loop_thread_id[0]

            # Saturated call MUST immediately return 503 (zero unbounded wait queue)
            r_sat = await client.post("/v1/infer", headers={_AUTH_HDR: _ACTIVE_TOK})
            assert r_sat.status_code == 503
            assert "Retry-After" not in r_sat.headers

            # Health remains responsive even while worker thread is blocked
            assert (await client.get("/health/live")).status_code == 200

            # Now release worker thread and wait briefly for callback cleanup
            backend.release.set()
            for _ in range(50):
                if app.state.admission.active == 0:
                    break
                await asyncio.sleep(0.01)
            assert app.state.admission.active == 0

            # Recovery: subsequent request succeeds cleanly
            backend.entered.clear()
            r_ok = await client.post("/v1/infer", headers={_AUTH_HDR: _ACTIVE_TOK})
            assert r_ok.status_code == 200
            assert r_ok.json()["status"] == "NOT_TRAINED"

    asyncio.run(_run())
    snap = app.state.admission.snapshot_counters()
    assert snap["active"] == 0
    assert snap["timed_out"] == 1
    assert snap["rejected_capacity"] == 1
    assert snap["late_completions"] == 1
    assert _ACTIVE_TOK not in caplog.text


def test_cvp11_permit_released_on_worker_exception() -> None:
    backend = _GatedBackend()
    backend.should_raise = RuntimeError("internal boom")
    backend.release.set()
    app = create_cropvision_app(
        backend=backend,
        service_token=_ACTIVE_TOK,
        max_in_flight=1,
        max_request_body_bytes=_BODY_LIMIT,
    )
    with TestClient(app, raise_server_exceptions=False) as client:
        res = client.post("/v1/infer", headers={_AUTH_HDR: _ACTIVE_TOK})
        assert res.status_code == 500
    assert app.state.admission.active == 0
    assert app.state.admission.snapshot_counters()["failed"] == 1


def test_cvp16_to_cvp18_and_cvp30_shutdown_and_missing_resource_config(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """CVP-16..CVP-18 & CVP-30: no unvalidated defaults; shutdown rejects new work."""
    monkeypatch.delenv("CROPVISION_MAX_IN_FLIGHT", raising=False)
    monkeypatch.delenv("CROPVISION_MAX_REQUEST_BODY_BYTES", raising=False)
    unconf = create_cropvision_app(service_token=_ACTIVE_TOK)
    assert unconf.state.resource_config.configured is False
    with TestClient(unconf) as c_un:
        assert c_un.get("/health/live").status_code == 200
        ready = c_un.get("/health/ready")
        assert ready.status_code == 503
        assert ready.json()["admission_configured"] is False
        assert c_un.post("/v1/infer", headers={_AUTH_HDR: _ACTIVE_TOK}).status_code == 503

    # Shutdown flag rejects new work with 503
    app = create_cropvision_app(
        service_token=_ACTIVE_TOK,
        max_in_flight=1,
        max_request_body_bytes=_BODY_LIMIT,
        shutdown_drain_seconds=0.5,
    )
    app.state.admission.begin_shutdown()
    with TestClient(app) as c_sd:
        assert c_sd.get("/health/ready").status_code == 503
        assert c_sd.post("/v1/infer", headers={_AUTH_HDR: _ACTIVE_TOK}).status_code == 503
    assert app.state.admission.snapshot_counters()["rejected_shutdown"] >= 1


def test_cvp19_to_cvp25_content_length_and_streamed_body_limits() -> None:
    """CVP-19..CVP-25: duplicate/malformed/oversized Content-Length and chunked stream cap."""
    app = create_cropvision_app(
        service_token=_ACTIVE_TOK,
        max_in_flight=1,
        max_upload_bytes=1024,
        max_request_body_bytes=2048,
    )
    auth_hdr = (b"x-cropvision-service-token", _ACTIVE_TOK.encode("ascii"))

    # Duplicate Content-Length -> 400 pre-body
    st_dup, _, rc_dup = asyncio.run(
        _raw_asgi_call(
            app,
            headers=[auth_hdr, (b"content-length", b"10"), (b"content-length", b"10")],
        )
    )
    assert st_dup == 400 and rc_dup == 0

    # Malformed Content-Length -> 400 pre-body
    st_bad, _, rc_bad = asyncio.run(
        _raw_asgi_call(app, headers=[auth_hdr, (b"content-length", b"abc")])
    )
    assert st_bad == 400 and rc_bad == 0

    # Oversized Content-Length -> 413 pre-body (zero receive calls)
    st_big, _, rc_big = asyncio.run(
        _raw_asgi_call(app, headers=[auth_hdr, (b"content-length", b"4096")])
    )
    assert st_big == 413 and rc_big == 0

    # Missing Content-Length + streamed chunks exceeding max_request_body_bytes -> 413
    # Also verify exact ASGI response framing (single start, single body, matching Content-Length).
    scope: dict[str, Any] = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/v1/infer",
        "raw_path": b"/v1/infer",
        "query_string": b"",
        "root_path": "",
        "headers": [auth_hdr, (b"content-type", b"multipart/form-data; boundary=----b")],
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 8001),
    }
    sent_chunks = [b"a" * 1500, b"b" * 1500]
    messages: list[dict[str, Any]] = []

    async def _recv() -> dict[str, Any]:
        if sent_chunks:
            chunk = sent_chunks.pop(0)
            return {"type": "http.request", "body": chunk, "more_body": bool(sent_chunks)}
        return {"type": "http.disconnect"}

    async def _snd(msg: dict[str, Any]) -> None:
        messages.append(msg)

    asyncio.run(app(scope, _recv, _snd))
    starts = [m for m in messages if m["type"] == "http.response.start"]
    bodies = [m for m in messages if m["type"] == "http.response.body"]
    assert len(starts) == 1 and starts[0]["status"] == 413
    assert len(bodies) == 1
    cl_vals = [v for k, v in starts[0]["headers"] if k.lower() == b"content-length"]
    assert len(cl_vals) == 1 and int(cl_vals[0]) == len(bodies[0]["body"])
    assert b"multipart" not in bodies[0]["body"].lower()
    assert app.state.admission.active == 0


def test_p24f_submit_failure_prestart_cancel_observability_and_503_classification(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify submit failure, pre-start future cancel, counters, and bounded 503 codes."""
    import concurrent.futures

    from ml.inference.engine import HttpInferenceClient

    app = create_cropvision_app(
        service_token=_ACTIVE_TOK,
        max_in_flight=1,
        max_request_body_bytes=_BODY_LIMIT,
    )
    adm = app.state.admission

    # 1. Executor submission failure releases permit cleanly
    permit1, _ = adm.try_acquire()
    assert permit1 is not None and adm.active == 1

    def _boom_submit(_fn: Any) -> Any:
        raise RuntimeError("executor rejected")

    real_exec = adm._executor
    assert real_exec is not None
    monkeypatch.setattr(real_exec, "submit", _boom_submit)
    with pytest.raises(RuntimeError, match="executor rejected"):
        adm.submit_work(permit1, lambda: None)
    assert adm.active == 0 and permit1.released is True

    # 2. Pre-start future cancellation releases permit via done callback
    cancelled_fut: concurrent.futures.Future[Any] = concurrent.futures.Future()
    cancelled_fut.cancel()
    permit2, _ = adm.try_acquire()
    assert permit2 is not None and adm.active == 1
    monkeypatch.setattr(real_exec, "submit", lambda _fn: cancelled_fut)
    adm.submit_work(permit2, lambda: None)
    assert adm.active == 0 and permit2.released is True
    snap = adm.snapshot_counters()
    assert snap["permits_released"] == 2 and snap["active_workers"] == 0

    # 3. Auth rejection counter increments safely
    st_auth, _, _ = asyncio.run(_raw_asgi_call(app))
    assert st_auth == 401
    assert adm.snapshot_counters()["auth_rejected"] == 1

    # 4. HttpInferenceClient distinguishes bounded 503 error_code and hides untrusted body
    canary = "UPSTREAM_CANARY_503_BODY"
    responses = [
        httpx.Response(503, json={"error_code": "INFERENCE_OVERLOADED", "detail": canary}),
        httpx.Response(503, json={"error_code": "INFERENCE_SHUTTING_DOWN", "detail": canary}),
        httpx.Response(503, json={"error_code": "INFERENCE_NOT_CONFIGURED", "detail": canary}),
        httpx.Response(503, json={"error_code": f"ARBITRARY_{canary}", "detail": canary}),
        httpx.Response(503, text=f"raw gateway error {canary}"),
        httpx.Response(429, json={"detail": canary}),
    ]
    expected_flags = [
        "INFERENCE_OVERLOADED",
        "INFERENCE_SHUTTING_DOWN",
        "INFERENCE_NOT_CONFIGURED",
        "INFERENCE_SERVICE_UNAVAILABLE",
        "INFERENCE_SERVICE_UNAVAILABLE",
        "INFERENCE_OVERLOADED",
    ]
    real_client = httpx.Client

    for resp, exp_flag in zip(responses, expected_flags, strict=True):
        transport = httpx.MockTransport(lambda _req, r=resp: r)
        monkeypatch.setattr(
            "ml.inference.engine.httpx.Client",
            lambda *a, t=transport, **kw: real_client(*a, transport=t, **kw),
        )
        client = HttpInferenceClient("https://cv.example.test", service_token=_ACTIVE_TOK)
        out = client.predict(_make_png(), crop_code="maize")
        assert out.status == "MODEL_UNAVAILABLE"
        assert exp_flag in out.uncertainty_flags
        assert "INFERENCE_HTTP_ERROR" in out.uncertainty_flags
        assert canary not in out.message
        assert all(canary not in f for f in out.uncertainty_flags)
