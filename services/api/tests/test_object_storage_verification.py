"""Phase 21 Workstream D: Ephemeral loopback SigV4 S3-compatible verification (D1–D18)."""

from __future__ import annotations

import hashlib
import hmac
import threading
import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, quote, urlencode, urlsplit

import httpx
import pytest
from app.adapters.storage import S3ObjectStorageAdapter, _signing_key
from app.core.schemas import ComponentStatus

_TEST_BUCKET = "geobal-test-bucket"
_TEST_REGION = "us-east-1"
_TEST_AK = "AKIATESTLOCAL123"
_TEST_SK = "SECRETTESTLOCAL456789"  # noqa: S105


class _EphemeralS3State:
    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}
        self.force_status: int | None = None
        self.delay_seconds: float = 0.0
        self.drop_connection_on_put: bool = False


def _make_handler(state: _EphemeralS3State) -> type[BaseHTTPRequestHandler]:
    class _S3Handler(BaseHTTPRequestHandler):
        def log_message(self, _format: str, *_args: Any) -> None:
            return

        def _verify_sigv4(self, method: str) -> tuple[bool, int, str]:
            parsed = urlsplit(self.path)
            qs = parse_qs(parsed.query)
            alg = qs.get("X-Amz-Algorithm", [""])[0]
            cred = qs.get("X-Amz-Credential", [""])[0]
            amz_date = qs.get("X-Amz-Date", [""])[0]
            expires_raw = qs.get("X-Amz-Expires", ["0"])[0]
            sig = qs.get("X-Amz-Signature", [""])[0]
            signed_headers = qs.get("X-Amz-SignedHeaders", [""])[0]

            if alg != "AWS4-HMAC-SHA256" or signed_headers != "host":
                return False, 403, "Invalid signing algorithm"
            cred_parts = cred.split("/")
            if len(cred_parts) != 5 or cred_parts[0] != _TEST_AK:
                return False, 403, "Invalid access key"
            date_stamp, region, service, req_tag = cred_parts[1:]
            if region != _TEST_REGION or service != "s3" or req_tag != "aws4_request":
                return False, 403, "Invalid credential scope"

            try:
                signed_dt = datetime.strptime(amz_date, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
                expires = int(expires_raw)
            except ValueError:
                return False, 403, "Invalid timestamp or expiry"
            if datetime.now(UTC) > signed_dt + timedelta(seconds=expires):
                return False, 403, "Request has expired"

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
                _signing_key(_TEST_SK, date_stamp, region),
                sts.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            if not hmac.compare_digest(expected, sig):
                return False, 403, "Signature mismatch"
            return True, 200, "OK"

        def _extract_bucket_key(self) -> tuple[str, str] | None:
            parts = urlsplit(self.path).path.lstrip("/").split("/", 1)
            if len(parts) != 2:
                return None
            return parts[0], parts[1]

        def _dispatch(self, method: str) -> None:
            if state.delay_seconds > 0:
                time.sleep(state.delay_seconds)
            if state.force_status is not None:
                if method in {"PUT", "POST"}:
                    length = int(self.headers.get("Content-Length", "0"))
                    if length > 0:
                        self.rfile.read(length)
                self.send_response(state.force_status)
                self.end_headers()
                return

            ok, code, msg = self._verify_sigv4(method)
            if not ok:
                self.send_response(code)
                self.end_headers()
                self.wfile.write(msg.encode("utf-8"))
                return

            bk = self._extract_bucket_key()
            if bk is None:
                # S3 HeadBucket (path-style HEAD /{bucket})
                bucket_only = urlsplit(self.path).path.lstrip("/").rstrip("/")
                if method == "HEAD" and bucket_only and "/" not in bucket_only:
                    self.send_response(200 if bucket_only == _TEST_BUCKET else 404)
                    self.end_headers()
                    return
                self.send_response(404)
                self.end_headers()
                return
            if bk[0] != _TEST_BUCKET:
                self.send_response(404)
                self.end_headers()
                return
            _bucket, key = bk

            if method == "PUT":
                if state.drop_connection_on_put:
                    self.connection.close()
                    return
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length)
                ctype = self.headers.get("Content-Type", "application/octet-stream")
                state.objects[key] = (body, ctype)
                self.send_response(200)
                self.end_headers()
                return

            if method == "HEAD":
                if key in state.objects:
                    self.send_response(200)
                else:
                    self.send_response(404)
                self.end_headers()
                return

            if method == "GET":
                if key not in state.objects:
                    self.send_response(404)
                    self.end_headers()
                    return
                body, ctype = state.objects[key]
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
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

        def do_PUT(self) -> None:  # noqa: N802
            self._dispatch("PUT")

        def do_GET(self) -> None:  # noqa: N802
            self._dispatch("GET")

        def do_HEAD(self) -> None:  # noqa: N802
            self._dispatch("HEAD")

        def do_DELETE(self) -> None:  # noqa: N802
            self._dispatch("DELETE")

    return _S3Handler


@pytest.fixture
def ephemeral_s3() -> Iterator[tuple[str, _EphemeralS3State]]:
    state = _EphemeralS3State()
    server = ThreadingHTTPServer(("127.0.0.1", 0), _make_handler(state))
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}", state
    finally:
        server.shutdown()
        server.server_close()


def test_loopback_s3_d1_to_d18_matrix(ephemeral_s3: tuple[str, _EphemeralS3State]) -> None:
    endpoint, state = ephemeral_s3
    s3 = S3ObjectStorageAdapter(
        endpoint_url=endpoint,
        region=_TEST_REGION,
        bucket=_TEST_BUCKET,
        access_key_id=_TEST_AK,
        secret_access_key=_TEST_SK,
        timeout_seconds=0.5,
        addressing_style="path",
        max_object_bytes=1024,
    )

    # D1 & D2: Upload and download with real SigV4 verification
    key = "orgs/p21/obs/1/leaf.png"
    assert s3.put_bytes(key, b"leaf-image-bytes", "image/png") == key
    assert s3.get_bytes(key) == b"leaf-image-bytes"

    # D3, D4, D5: Presigned URL generation, expiry enforcement, and signature tamper rejection
    url = s3.presign_url(key, method="GET", expires_in=60)
    assert httpx.get(url).status_code == 200
    expired_url = s3.presign_url(
        key, method="GET", expires_in=1, now=datetime.now(UTC) - timedelta(seconds=10)
    )
    assert httpx.get(expired_url).status_code == 403
    tampered_url = url[:-4] + ("0000" if url[-4:] != "0000" else "1111")
    assert httpx.get(tampered_url).status_code == 403

    # D6 & D7: Path-style HeadBucket health probe + virtual-hosted-style URL formatting
    health = s3.health_check()
    assert health.status == ComponentStatus.HEALTHY
    assert health.endpoint_available is True
    assert health.bucket_ready is True
    assert health.reason == "bucket_ready"
    virt = S3ObjectStorageAdapter(
        endpoint_url="https://s3.example.test",
        region=_TEST_REGION,
        bucket=_TEST_BUCKET,
        access_key_id=_TEST_AK,
        secret_access_key=_TEST_SK,
        addressing_style="virtual",
    )
    assert virt.presign_url(key).startswith(f"https://{_TEST_BUCKET}.s3.example.test/{key}?")

    # D8 & D14: Invalid credentials -> 403 with redacted error (no secret/signature leaked)
    bad_cred = S3ObjectStorageAdapter(
        endpoint_url=endpoint,
        region=_TEST_REGION,
        bucket=_TEST_BUCKET,
        access_key_id="WRONG_KEY",
        secret_access_key="WRONG_SECRET",  # noqa: S106
    )
    with pytest.raises(OSError) as exc_cred:
        bad_cred.get_bytes(key)
    assert "HTTP_403" in str(exc_cred.value)
    assert "WRONG_SECRET" not in str(exc_cred.value)
    assert "X-Amz-Signature" not in str(exc_cred.value)

    # D9: Invalid bucket -> 404 (HeadBucket distinguishes endpoint reachable vs bucket missing)
    bad_bucket = S3ObjectStorageAdapter(
        endpoint_url=endpoint,
        region=_TEST_REGION,
        bucket="missing-bucket",
        access_key_id=_TEST_AK,
        secret_access_key=_TEST_SK,
    )
    bad_health = bad_bucket.health_check()
    assert bad_health.status == ComponentStatus.UNAVAILABLE
    assert bad_health.endpoint_available is True
    assert bad_health.bucket_ready is False
    assert bad_health.reason == "bucket_not_found"
    with pytest.raises(OSError, match="HTTP_404"):
        bad_bucket.get_bytes(key)

    # D15 & D16: Oversized upload and empty content_type rejected client-side
    with pytest.raises(ValueError, match="maximum allowed size"):
        s3.put_bytes(key, b"x" * 2048, "image/png")
    with pytest.raises(ValueError, match="content_type"):
        s3.put_bytes(key, b"abc", "   ")

    # D12 & D13: Delete and idempotent repeat delete (404 treated as clean success)
    s3.delete(key)
    assert key not in state.objects
    s3.delete(key)

    # D17: Storage availability failure (503)
    state.force_status = 503
    assert s3.health_check().status == ComponentStatus.UNAVAILABLE
    with pytest.raises(OSError, match="HTTP_503"):
        s3.put_bytes(key, b"data", "image/png")
    state.force_status = None

    # D10: Network timeout
    state.delay_seconds = 1.0
    with pytest.raises(OSError, match="Timeout"):
        s3.get_bytes(key)
    state.delay_seconds = 0.0

    # D11: Interrupted mid-upload connection reset
    state.drop_connection_on_put = True
    with pytest.raises(OSError):
        s3.put_bytes(key, b"partial", "image/png")
    state.drop_connection_on_put = False
    assert key not in state.objects
