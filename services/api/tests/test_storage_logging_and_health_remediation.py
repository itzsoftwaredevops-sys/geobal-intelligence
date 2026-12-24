"""Phase 22 Track B4.1: Regression tests for presigned URL redaction & health-check semantics.

All HTTP interactions run against an in-process loopback server (127.0.0.1:0) or
httpx.MockTransport with synthetic credentials/tokens only. Real cloud providers are
NOT tested here.
"""

from __future__ import annotations

import hashlib
import hmac
import io
import json
import logging
import socket
import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from unittest.mock import patch
from urllib.parse import parse_qs, quote, urlencode, urlsplit

import httpx
import pytest
from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.storage import (
    S3ObjectStorageAdapter,
    _signing_key,
)
from app.core.config import Settings
from app.core.logging import (
    JsonLogFormatter,
    configure_logging,
    ensure_safe_http_client_logging,
    redact_presigned_urls,
)
from app.core.schemas import ComponentStatus
from app.main import create_app
from app.services.offhost_backup import (
    BackupLifecycleState,
    OffHostBackupCoordinator,
    redact_storage_secrets,
)
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine

_BUCKET = "geobal-b41-test-bucket"
_REGION = "us-east-1"
_AK = "AKIAB41SYNTHETIC999"
_SK = "SECRETB41SYNTHETICKEY123456"  # noqa: S105
_SEC_TOKEN = "FwoGZXIvYXdzEBYaD_SYNTHETIC_TOKEN_XYZ"  # noqa: S105


class _B41State:
    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}
        self.head_bucket_status: int | None = None
        self.transient_503_remaining: int = 0
        self.delay_seconds: float = 0.0


def _make_handler(state: _B41State) -> type[BaseHTTPRequestHandler]:
    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, _format: str, *_args: Any) -> None:
            return

        def _verify_sigv4(self, method: str) -> tuple[bool, int]:
            parsed = urlsplit(self.path)
            qs = parse_qs(parsed.query, keep_blank_values=True)
            cred = qs.get("X-Amz-Credential", [""])[0]
            amz_date = qs.get("X-Amz-Date", [""])[0]
            expires_raw = qs.get("X-Amz-Expires", ["0"])[0]
            sig = qs.get("X-Amz-Signature", [""])[0]
            parts = cred.split("/")
            if len(parts) != 5 or parts[0] != _AK:
                return False, 403
            date_stamp, region, service, req_tag = parts[1:]
            if region != _REGION or service != "s3" or req_tag != "aws4_request":
                return False, 403
            try:
                signed_dt = datetime.strptime(amz_date, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
                expires = int(expires_raw)
            except ValueError:
                return False, 403
            if datetime.now(UTC) > signed_dt + timedelta(seconds=expires):
                return False, 403
            host = self.headers.get("Host", "")
            params = [(k, v[0]) for k, v in qs.items() if k != "X-Amz-Signature"]
            canonical_qs = urlencode(sorted(params), quote_via=quote, safe="-_.~")
            canonical_req = "\n".join(
                [method, parsed.path, canonical_qs, f"host:{host}\n", "host", "UNSIGNED-PAYLOAD"]
            )
            scope = f"{date_stamp}/{region}/s3/aws4_request"
            sts = "\n".join(
                [
                    "AWS4-HMAC-SHA256",
                    amz_date,
                    scope,
                    hashlib.sha256(canonical_req.encode("utf-8")).hexdigest(),
                ]
            )
            expected = hmac.new(
                _signing_key(_SK, date_stamp, region),
                sts.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            ok = hmac.compare_digest(expected, sig)
            return (ok, 200 if ok else 403)

        def _dispatch(self, method: str) -> None:
            import time

            if state.delay_seconds > 0:
                time.sleep(state.delay_seconds)
            if state.transient_503_remaining > 0:
                if method in {"PUT", "POST"}:
                    length = int(self.headers.get("Content-Length", "0"))
                    if length > 0:
                        self.rfile.read(length)
                state.transient_503_remaining -= 1
                self.send_response(503)
                self.end_headers()
                return

            parsed = urlsplit(self.path)
            host = self.headers.get("Host", "")
            raw_path = parsed.path.lstrip("/")
            is_virtual = host.startswith(f"{_BUCKET}.")

            # HeadBucket probe (path-style HEAD /{bucket} or virtual-hosted HEAD /)
            if method == "HEAD" and (
                (is_virtual and raw_path == "") or (not is_virtual and "/" not in raw_path)
            ):
                if state.head_bucket_status is not None:
                    self.send_response(state.head_bucket_status)
                    self.end_headers()
                    return
                ok, code = self._verify_sigv4(method)
                if not ok:
                    self.send_response(code)
                    self.end_headers()
                    return
                bucket_ok = is_virtual or raw_path == _BUCKET
                self.send_response(200 if bucket_ok else 404)
                self.end_headers()
                return

            ok, code = self._verify_sigv4(method)
            if not ok:
                self.send_response(code)
                self.end_headers()
                return

            if is_virtual:
                bucket, key = _BUCKET, raw_path
            else:
                split = raw_path.split("/", 1)
                if len(split) != 2:
                    self.send_response(404)
                    self.end_headers()
                    return
                bucket, key = split

            if bucket != _BUCKET:
                self.send_response(404)
                self.end_headers()
                return

            if method == "PUT":
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length) if length > 0 else b""
                ctype = self.headers.get("Content-Type", "application/octet-stream")
                state.objects[key] = (body, ctype)
                self.send_response(200)
                self.end_headers()
                return

            if method == "HEAD":
                if key not in state.objects:
                    self.send_response(404)
                    self.end_headers()
                    return
                body, ctype = state.objects[key]
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Content-Type", ctype)
                self.end_headers()
                return

            if method == "GET":
                if key not in state.objects:
                    self.send_response(404)
                    self.end_headers()
                    return
                body, ctype = state.objects[key]
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Content-Type", ctype)
                self.end_headers()
                self.wfile.write(body)
                return

            if method == "DELETE":
                existed = state.objects.pop(key, None) is not None
                self.send_response(204 if existed else 404)
                self.end_headers()
                return

            self.send_response(405)
            self.end_headers()

        def do_HEAD(self) -> None:  # noqa: N802
            self._dispatch("HEAD")

        def do_GET(self) -> None:  # noqa: N802
            self._dispatch("GET")

        def do_PUT(self) -> None:  # noqa: N802
            self._dispatch("PUT")

        def do_DELETE(self) -> None:  # noqa: N802
            self._dispatch("DELETE")

    return _Handler


@pytest.fixture
def b41_s3() -> Iterator[tuple[str, _B41State]]:
    state = _B41State()
    server = ThreadingHTTPServer(("127.0.0.1", 0), _make_handler(state))
    host, port = server.server_address
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://{host}:{port}", state
    finally:
        server.shutdown()
        server.server_close()


def _adapter(
    endpoint: str,
    *,
    bucket: str = _BUCKET,
    ak: str = _AK,
    sk: str = _SK,
    addressing_style: str = "path",
    timeout: float = 2.0,
    max_retries: int = 0,
) -> S3ObjectStorageAdapter:
    return S3ObjectStorageAdapter(
        endpoint_url=endpoint,
        region=_REGION,
        bucket=bucket,
        access_key_id=ak,
        secret_access_key=sk,
        timeout_seconds=timeout,
        addressing_style=addressing_style,  # type: ignore[arg-type]
        verify_tls=False,
        max_retries=max_retries,
        retry_backoff_seconds=0.01,
    )


def _capture_json_root_logs() -> tuple[io.StringIO, logging.Handler, list[logging.Handler], int]:
    root = logging.getLogger()
    old_handlers = list(root.handlers)
    old_level = root.level
    buf = io.StringIO()
    handler = logging.StreamHandler(buf)
    handler.setFormatter(JsonLogFormatter("geobal-api"))
    root.handlers = [handler]
    root.setLevel(logging.INFO)
    return buf, handler, old_handlers, old_level


def _restore_root_logs(old_handlers: list[logging.Handler], old_level: int) -> None:
    root = logging.getLogger()
    root.handlers = old_handlers
    root.setLevel(old_level)


# ---------------------------------------------------------------------------
# Workstream A — Presigned URL Logging & Redaction (10 scenarios)
# ---------------------------------------------------------------------------


def test_runtime_httpx_and_httpcore_logger_levels() -> None:
    httpx_logger = logging.getLogger("httpx")
    httpcore_logger = logging.getLogger("httpcore")
    httpx_logger.setLevel(logging.INFO)
    httpcore_logger.setLevel(logging.DEBUG)

    configure_logging(level="INFO", service_name="geobal-api")
    assert httpx_logger.level == logging.WARNING
    assert httpcore_logger.level == logging.WARNING

    # Even if lowered later, adapter init raises it back to WARNING (WARNING stays enabled).
    httpx_logger.setLevel(logging.INFO)
    _adapter("https://s3.example.test")
    assert httpx_logger.level == logging.WARNING
    assert httpx_logger.isEnabledFor(logging.WARNING) is True

    # Higher explicit threshold (ERROR) is preserved.
    httpx_logger.setLevel(logging.ERROR)
    ensure_safe_http_client_logging()
    assert httpx_logger.level == logging.ERROR
    httpx_logger.setLevel(logging.WARNING)


def test_live_presigned_get_put_fail_retry_timeout_logs_never_leak_secrets(
    b41_s3: tuple[str, _B41State],
) -> None:
    endpoint, state = b41_s3
    configure_logging(level="INFO", service_name="geobal-api")
    buf, _handler, old_handlers, old_level = _capture_json_root_logs()
    try:
        s3 = _adapter(endpoint, max_retries=1)
        get_url = s3.presign_url("logs/doc.bin", method="GET", expires_in=120)
        put_url = s3.presign_url("logs/doc.bin", method="PUT", expires_in=120)
        get_sig = parse_qs(urlsplit(get_url).query)["X-Amz-Signature"][0]
        put_sig = parse_qs(urlsplit(put_url).query)["X-Amz-Signature"][0]

        # Successful PUT and GET
        s3.put_bytes("logs/doc.bin", b"synthetic-bytes", "application/octet-stream")
        assert s3.get_bytes("logs/doc.bin") == b"synthetic-bytes"

        # Transient 503 retry recovery
        state.transient_503_remaining = 1
        s3.put_bytes("logs/retry.bin", b"retried", "application/octet-stream")

        # Failed requests (404 & 403)
        with pytest.raises(OSError, match="HTTP_404"):
            s3.get_bytes("logs/missing.bin")
        bad_s3 = _adapter(endpoint, ak="AKIAWRONG987654", sk="WRONGSK987654")
        with pytest.raises(OSError, match="HTTP_403"):
            bad_s3.get_bytes("logs/doc.bin")

        # Timeout request
        state.delay_seconds = 0.2
        slow_s3 = _adapter(endpoint, timeout=0.05)
        with pytest.raises(OSError, match="Timeout"):
            slow_s3.get_bytes("logs/doc.bin")
        state.delay_seconds = 0.0

        log_output = buf.getvalue()
        # No synthetic presigned auth material may appear anywhere in logs.
        for secret in (_AK, _SK, "AKIAWRONG987654", "WRONGSK987654", get_sig, put_sig):
            assert secret not in log_output
        assert "X-Amz-Signature=" not in log_output
        assert "X-Amz-Credential=" not in log_output

        # Useful operational warnings remain visible.
        assert "storage_operation_failed" in log_output
        assert "HTTP_404" in log_output
        assert "HTTP_403" in log_output
        assert "ReadTimeout" in log_output
    finally:
        _restore_root_logs(old_handlers, old_level)


def test_redaction_helper_case_variants_encoded_exceptions_and_malformed_urls() -> None:
    sig_val = "a1b2c3d4e5f6deadbeef"
    raw_url = (
        f"https://bucket.s3.example.test/farms/1.jpg"
        f"?X-Amz-Algorithm=AWS4-HMAC-SHA256"
        f"&X-Amz-Credential={_AK}/20261224/us-east-1/s3/aws4_request"
        f"&X-Amz-Security-Token={_SEC_TOKEN}"
        f"&X-Amz-Signature={sig_val}"
        f"&AWSAccessKeyId={_AK}"
        f"&token=tok_secret_99"
    )
    cleaned = redact_presigned_urls(raw_url)
    for secret in (_AK, _SEC_TOKEN, sig_val, "tok_secret_99"):
        assert secret not in cleaned
    # Safe diagnostic host/path remains preserved.
    assert "https://bucket.s3.example.test/farms/1.jpg" in cleaned
    assert "X-Amz-Signature=[REDACTED]" in cleaned

    # Case variations & URL-encoded separators (%3D / %26)
    encoded_mixed = (
        f"x-amz-signature%3D{sig_val}%26X-AMZ-CREDENTIAL%3D{_AK}%2Fscope"
        f"%26x-amz-Security-Token%3D{_SEC_TOKEN}"
    )
    cleaned_enc = redact_presigned_urls(encoded_mixed)
    for secret in (_AK, _SEC_TOKEN, sig_val):
        assert secret not in cleaned_enc

    # Malformed URL + Authorization header
    malformed = f"http://[::1]:bad/path?Signature={sig_val} Authorization: Bearer jwt_secret_xyz"
    cleaned_mal = redact_presigned_urls(malformed)
    assert sig_val not in cleaned_mal
    assert "jwt_secret_xyz" not in cleaned_mal
    assert "Authorization: [REDACTED]" in cleaned_mal

    # Exception traceback redaction through JsonLogFormatter
    formatter = JsonLogFormatter("geobal-api")
    try:
        raise RuntimeError(f"failed GET {raw_url}")
    except RuntimeError:
        import sys

        rec = logging.LogRecord(
            "geobal.test", logging.ERROR, __file__, 1, f"req failed {raw_url}", (), sys.exc_info()
        )
        formatted = formatter.format(rec)
    for secret in (_AK, _SEC_TOKEN, sig_val, "tok_secret_99"):
        assert secret not in formatted
    assert "RuntimeError" in formatted

    # offhost_backup.redact_storage_secrets reuses centralized redaction
    assert _SEC_TOKEN not in redact_storage_secrets(f"err {raw_url}")
    assert sig_val not in redact_storage_secrets(f"err {raw_url}")


# ---------------------------------------------------------------------------
# Workstream B — Storage Health-Check Semantics (12 scenarios)
# ---------------------------------------------------------------------------


def test_health_check_valid_bucket_and_missing_object_separation(
    b41_s3: tuple[str, _B41State], monkeypatch: pytest.MonkeyPatch
) -> None:
    endpoint, _state = b41_s3
    s3 = _adapter(endpoint, addressing_style="path")

    # 1. Valid endpoint + valid bucket (path-style)
    h = s3.health_check()
    assert h.status == ComponentStatus.HEALTHY
    assert h.endpoint_available is True
    assert h.bucket_ready is True
    assert h.reason == "bucket_ready"

    # 1b. Valid endpoint + valid bucket (virtual-hosted-style)
    virt_host = f"{_BUCKET}.127.0.0.1"
    real_gai = socket.getaddrinfo

    def _gai(host: Any, port: Any, *args: Any, **kwargs: Any) -> list[Any]:
        return real_gai("127.0.0.1" if host == virt_host else host, port, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", _gai)
    vh = _adapter(endpoint, addressing_style="virtual").health_check()
    assert vh.status == ComponentStatus.HEALTHY
    assert vh.endpoint_available is True
    assert vh.bucket_ready is True

    # 3. Missing object does NOT make valid bucket/storage unhealthy
    assert s3.head_object("does/not/exist.bin") is None
    with pytest.raises(OSError, match="HTTP_404"):
        s3.get_bytes("does/not/exist.bin")
    h_after = s3.health_check()
    assert h_after.status == ComponentStatus.HEALTHY
    assert h_after.bucket_ready is True


@pytest.mark.parametrize(
    ("status_code", "expected_endpoint", "expected_bucket", "expected_reason"),
    [
        (404, True, False, "bucket_not_found"),
        (401, True, False, "authentication_failed"),
        (403, True, False, "access_denied"),
        (500, False, False, "server_error"),
        (503, False, False, "server_error"),
        (400, True, False, "unexpected_client_error"),
        (405, True, False, "unexpected_client_error"),
        (307, True, False, "unexpected_response"),
        (204, True, False, "unexpected_response"),
    ],
)
def test_health_check_status_code_semantics(
    b41_s3: tuple[str, _B41State],
    status_code: int,
    expected_endpoint: bool,
    expected_bucket: bool,
    expected_reason: str,
) -> None:
    endpoint, state = b41_s3
    state.head_bucket_status = status_code
    h = _adapter(endpoint).health_check()
    assert h.status == ComponentStatus.UNAVAILABLE
    assert h.endpoint_available is expected_endpoint
    assert h.bucket_ready is expected_bucket
    assert h.reason == expected_reason
    assert _SK not in (h.detail or "")
    assert "X-Amz-Signature" not in (h.detail or "")


@pytest.mark.parametrize(
    ("exc", "expected_reason"),
    [
        (httpx.ReadTimeout("timeout https://s3.test?X-Amz-Signature=deadbeef"), "endpoint_timeout"),
        (httpx.ConnectTimeout("connect timeout"), "endpoint_timeout"),
        (httpx.ConnectError("DNS failed"), "endpoint_unreachable"),
        (httpx.RemoteProtocolError("malformed HTTP response"), "malformed_response"),
    ],
)
def test_health_check_transport_error_semantics_and_redaction(
    exc: httpx.HTTPError, expected_reason: str
) -> None:
    s3 = _adapter("https://s3.example.test")
    with patch.object(httpx.Client, "head", side_effect=exc):
        h = s3.health_check()
    assert h.status == ComponentStatus.UNAVAILABLE
    assert h.endpoint_available is False
    assert h.bucket_ready is False
    assert h.reason == expected_reason
    assert "deadbeef" not in (h.detail or "")
    assert "X-Amz-Signature" not in (h.detail or "")


def test_health_ready_endpoint_and_offhost_backup_with_missing_bucket(
    b41_s3: tuple[str, _B41State],
    tmp_path: Path,
    migrated_engine: Engine,
    temp_db_url: str,
) -> None:
    endpoint, _state = b41_s3
    settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "storage"),
        redis_url="memory://test",
    )

    # 11a. Missing bucket -> /health/ready returns 503 with explicit endpoint vs bucket fields
    missing_s3 = _adapter(endpoint, bucket="missing-b41-bucket")
    app_bad = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=missing_s3,
        queue=InMemoryTaskQueue(),
    )
    with TestClient(app_bad) as client:
        res_bad = client.get("/health/ready")
        assert res_bad.status_code == 503
        storage_comp = res_bad.json()["components"]["storage"]
        assert storage_comp["status"] == "unavailable"
        assert storage_comp["endpoint_available"] is True
        assert storage_comp["bucket_ready"] is False
        assert storage_comp["reason"] == "bucket_not_found"

    # 11b. Valid bucket -> /health/ready returns 200
    good_s3 = _adapter(endpoint)
    app_ok = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=good_s3,
        queue=InMemoryTaskQueue(),
    )
    with TestClient(app_ok) as client:
        res_ok = client.get("/health/ready")
        assert res_ok.status_code == 200
        storage_ok = res_ok.json()["components"]["storage"]
        assert storage_ok["status"] == "healthy"
        assert storage_ok["endpoint_available"] is True
        assert storage_ok["bucket_ready"] is True

    # 12. Off-host backup against missing bucket remains FAILED (never advances)
    enc = tmp_path / "b41.dump.enc"
    sha = tmp_path / "b41.dump.enc.sha256"
    meta = tmp_path / "b41.dump.enc.meta.json"
    payload = b"Salted__synthetic-b41"
    digest = hashlib.sha256(payload).hexdigest()
    enc.write_bytes(payload)
    sha.write_text(f"{digest}  b41.dump.enc\n", encoding="utf-8")
    meta.write_text(
        json.dumps(
            {
                "encrypted": True,
                "encryption_algorithm": "aes-256-cbc-pbkdf2-sha256",
                "sha256": digest,
                "size_bytes": len(payload),
            }
        ),
        encoding="utf-8",
    )
    backup_res = OffHostBackupCoordinator(missing_s3).execute_offhost_backup(enc, sha, meta)
    assert backup_res.state == BackupLifecycleState.FAILED
    assert backup_res.off_host_uploaded is False
    assert backup_res.remote_verified is False
    assert backup_res.restore_verified is False
