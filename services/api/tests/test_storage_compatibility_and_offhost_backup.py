"""Phase 22 Track B4: Loopback S3 compatibility contract (24 items) & off-host backup tests.

IMPORTANT: These tests run strictly against an in-process loopback HTTP mock implementing
AWS SigV4 (127.0.0.1:0) with synthetic encrypted fixtures. They do NOT test real cloud
provider endpoints (Cloudflare R2, AWS S3, Backblaze B2, RustFS, or Garage).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import socket
import threading
import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, urlencode, urlsplit
from uuid import uuid4

import httpx
import pytest
from app.adapters.storage import S3ObjectStorageAdapter, _signing_key
from app.core.config import Settings
from app.services.offhost_backup import (
    BackupLifecycleState,
    OffHostBackupCoordinator,
    redact_storage_secrets,
)

_BUCKET = "geobal-b4-contract-bucket"
_REGION = "us-east-1"
_AK = "AKIAB4TESTACCESSKEY"
_SK = "SECRETB4TESTKEY987654321"  # noqa: S105
_PART_ETAG_RE = re.compile(r"<PartNumber>(\d+)</PartNumber><ETag>&quot;([^&]+)&quot;</ETag>")


class _MockS3State:
    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], tuple[bytes, str, dict[str, str]]] = {}
        self.multipart_uploads: dict[
            str, tuple[str, str, str, dict[str, str], dict[int, bytes]]
        ] = {}
        self.aborted_upload_ids: list[str] = []
        self.transient_503_remaining: int = 0
        self.fail_put_status: int | None = None
        self.fail_put_part_number: int | None = None
        self.fail_delete_status: int | None = None
        self.delay_seconds: float = 0.0
        self.corrupt_get_for_suffix: str | None = None
        self.tamper_head_meta: dict[str, str] | None = None
        self.hide_head_for_key_suffix: str | None = None
        self.seen_hosts: list[str] = []
        self.put_count: int = 0


def _make_mock_handler(state: _MockS3State) -> type[BaseHTTPRequestHandler]:
    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, _format: str, *_args: Any) -> None:
            return

        def _verify_sigv4(self, method: str) -> tuple[bool, int, str]:
            parsed = urlsplit(self.path)
            qs = parse_qs(parsed.query, keep_blank_values=True)
            alg = qs.get("X-Amz-Algorithm", [""])[0]
            cred = qs.get("X-Amz-Credential", [""])[0]
            amz_date = qs.get("X-Amz-Date", [""])[0]
            expires_raw = qs.get("X-Amz-Expires", ["0"])[0]
            sig = qs.get("X-Amz-Signature", [""])[0]
            signed_headers = qs.get("X-Amz-SignedHeaders", [""])[0]

            if alg != "AWS4-HMAC-SHA256" or signed_headers != "host":
                return False, 403, "Invalid signing algorithm"
            cred_parts = cred.split("/")
            if len(cred_parts) != 5 or cred_parts[0] != _AK:
                return False, 403, "InvalidAccessKeyId"
            date_stamp, region, service, req_tag = cred_parts[1:]
            if region != _REGION or service != "s3" or req_tag != "aws4_request":
                return False, 403, "Invalid credential scope"

            try:
                signed_dt = datetime.strptime(amz_date, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
                expires = int(expires_raw)
            except ValueError:
                return False, 403, "Invalid timestamp"
            if datetime.now(UTC) > signed_dt + timedelta(seconds=expires):
                return False, 403, "ExpiredToken"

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
            if not hmac.compare_digest(expected, sig):
                return False, 403, "SignatureDoesNotMatch"
            return True, 200, "OK"

        def _extract_bucket_key(self) -> tuple[str, str] | None:
            host = self.headers.get("Host", "")
            state.seen_hosts.append(host)
            path = urlsplit(self.path).path.lstrip("/")
            if host.startswith(f"{_BUCKET}."):
                return (_BUCKET, path) if path else None
            parts = path.split("/", 1)
            if len(parts) != 2:
                return None
            return parts[0], parts[1]

        def _extract_meta(self) -> dict[str, str]:
            return {
                k[11:].lower(): v
                for k, v in self.headers.items()
                if k.lower().startswith("x-amz-meta-")
            }

        def _read_body(self) -> bytes:
            length = int(self.headers.get("Content-Length", "0"))
            return self.rfile.read(length) if length > 0 else b""

        def _dispatch(self, method: str) -> None:
            if state.delay_seconds > 0:
                time.sleep(state.delay_seconds)
            if state.transient_503_remaining > 0 and method in {"PUT", "POST", "GET", "HEAD"}:
                if method in {"PUT", "POST"}:
                    self._read_body()
                state.transient_503_remaining -= 1
                self.send_response(503)
                self.end_headers()
                return

            ok, code, msg = self._verify_sigv4(method)
            if not ok:
                if method in {"PUT", "POST"}:
                    self._read_body()
                self.send_response(code)
                self.end_headers()
                self.wfile.write(msg.encode("utf-8"))
                return

            bk = self._extract_bucket_key()
            if bk is None:
                # Support S3 HeadBucket (path-style HEAD /{bucket} or virtual HEAD /)
                host = self.headers.get("Host", "")
                raw_path = urlsplit(self.path).path.lstrip("/").rstrip("/")
                if method == "HEAD":
                    if host.startswith(f"{_BUCKET}.") and raw_path == "":
                        self.send_response(200)
                        self.end_headers()
                        return
                    if raw_path and "/" not in raw_path:
                        self.send_response(200 if raw_path == _BUCKET else 404)
                        self.end_headers()
                        return
                self.send_response(404)
                self.end_headers()
                return
            if bk[0] != _BUCKET:
                if method in {"PUT", "POST"}:
                    self._read_body()
                self.send_response(404)
                self.end_headers()
                return
            bucket, key = bk
            qs = parse_qs(urlsplit(self.path).query, keep_blank_values=True)

            if method == "POST" and "uploads" in qs:
                upload_id = f"mpu-{uuid4().hex[:12]}"
                ctype = self.headers.get("Content-Type", "application/octet-stream")
                state.multipart_uploads[upload_id] = (bucket, key, ctype, self._extract_meta(), {})
                body = (
                    f"<InitiateMultipartUploadResult><UploadId>{upload_id}</UploadId>"
                    "</InitiateMultipartUploadResult>"
                ).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/xml")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if method == "PUT" and "uploadId" in qs and "partNumber" in qs:
                upload_id = qs["uploadId"][0]
                part_num = int(qs["partNumber"][0])
                if state.fail_put_part_number == part_num:
                    self.send_response(500)
                    self.end_headers()
                    return
                entry = state.multipart_uploads.get(upload_id)
                if entry is None:
                    self.send_response(404)
                    self.end_headers()
                    return
                body = self._read_body()
                entry[4][part_num] = body
                etag = hashlib.sha256(body).hexdigest()[:32]
                self.send_response(200)
                self.send_header("ETag", f'"{etag}"')
                self.end_headers()
                return

            if method == "POST" and "uploadId" in qs:
                upload_id = qs["uploadId"][0]
                entry = state.multipart_uploads.pop(upload_id, None)
                if entry is None:
                    self.send_response(404)
                    self.end_headers()
                    return
                xml_body = self._read_body().decode("utf-8")
                ordered_parts = _PART_ETAG_RE.findall(xml_body)
                assembled = b"".join(entry[4][int(pnum)] for pnum, _etag in ordered_parts)
                state.objects[(entry[0], entry[1])] = (assembled, entry[2], entry[3])
                self.send_response(200)
                self.send_header("Content-Type", "application/xml")
                self.end_headers()
                self.wfile.write(b"<CompleteMultipartUploadResult/>")
                return

            if method == "DELETE" and "uploadId" in qs:
                upload_id = qs["uploadId"][0]
                state.multipart_uploads.pop(upload_id, None)
                state.aborted_upload_ids.append(upload_id)
                self.send_response(204)
                self.end_headers()
                return

            if method == "PUT":
                body = self._read_body()
                if state.fail_put_status is not None:
                    self.send_response(state.fail_put_status)
                    self.end_headers()
                    return
                ctype = self.headers.get("Content-Type", "application/octet-stream")
                state.objects[(bucket, key)] = (body, ctype, self._extract_meta())
                state.put_count += 1
                self.send_response(200)
                self.send_header("ETag", f'"{hashlib.sha256(body).hexdigest()[:32]}"')
                self.end_headers()
                return

            if method == "HEAD":
                if state.hide_head_for_key_suffix and key.endswith(state.hide_head_for_key_suffix):
                    self.send_response(404)
                    self.end_headers()
                    return
                obj = state.objects.get((bucket, key))
                if obj is None:
                    self.send_response(404)
                    self.end_headers()
                    return
                data, ctype, meta = obj
                merged_meta = dict(meta)
                if state.tamper_head_meta:
                    merged_meta.update(state.tamper_head_meta)
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Content-Type", ctype)
                self.send_header("ETag", f'"{hashlib.sha256(data).hexdigest()[:32]}"')
                for mk, mv in merged_meta.items():
                    self.send_header(f"x-amz-meta-{mk}", mv)
                self.end_headers()
                return

            if method == "GET":
                obj = state.objects.get((bucket, key))
                if obj is None:
                    self.send_response(404)
                    self.end_headers()
                    return
                data, ctype, meta = obj
                if state.corrupt_get_for_suffix and key.endswith(state.corrupt_get_for_suffix):
                    data = b"CORRUPTED" + data[9:]
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Content-Type", ctype)
                for mk, mv in meta.items():
                    self.send_header(f"x-amz-meta-{mk}", mv)
                self.end_headers()
                self.wfile.write(data)
                return

            if method == "DELETE":
                if state.fail_delete_status is not None:
                    self.send_response(state.fail_delete_status)
                    self.end_headers()
                    return
                existed = state.objects.pop((bucket, key), None)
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

        def do_POST(self) -> None:  # noqa: N802
            self._dispatch("POST")

        def do_DELETE(self) -> None:  # noqa: N802
            self._dispatch("DELETE")

    return _Handler


@pytest.fixture
def mock_s3() -> Iterator[tuple[str, _MockS3State]]:
    state = _MockS3State()
    server = ThreadingHTTPServer(("127.0.0.1", 0), _make_mock_handler(state))
    host, port = server.server_address
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://{host}:{port}", state
    finally:
        server.shutdown()
        server.server_close()


def _make_adapter(
    endpoint: str,
    *,
    bucket: str = _BUCKET,
    ak: str = _AK,
    sk: str = _SK,
    addressing_style: str = "path",
    timeout: float = 2.0,
    max_retries: int = 0,
    max_object_bytes: int = 1024 * 1024,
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
        max_object_bytes=max_object_bytes,
        max_retries=max_retries,
        retry_backoff_seconds=0.01,
    )


def _write_synthetic_backup(
    directory: Path,
    *,
    name: str = "geobal_20261224T120000Z.dump.enc",
    payload: bytes = b"Salted__synthetic-encrypted-pg-dump-payload-0123456789" * 4,
    encrypted: bool = True,
    algorithm: str = "aes-256-cbc-pbkdf2-sha256",
    tamper_checksum: bool = False,
) -> tuple[Path, Path, Path, str]:
    enc_path = directory / name
    sha_path = directory / f"{name}.sha256"
    meta_path = directory / f"{name}.meta.json"
    enc_path.write_bytes(payload)
    digest = hashlib.sha256(payload).hexdigest().lower()
    recorded_sha = ("0" * 64) if tamper_checksum else digest
    sha_path.write_text(f"{recorded_sha}  {name}\n", encoding="utf-8")
    meta_path.write_text(
        json.dumps(
            {
                "schema_version": "20261223_0002",
                "encrypted": encrypted,
                "encryption_algorithm": algorithm if encrypted else "",
                "sha256": recorded_sha,
                "size_bytes": len(payload),
                "off_host_uploaded": False,
                "restore_verified": False,
            }
        ),
        encoding="utf-8",
    )
    return enc_path, sha_path, meta_path, digest


# ---------------------------------------------------------------------------
# Workstream D — 24 Storage Compatibility Contract Items (Loopback Mock S3)
# ---------------------------------------------------------------------------


def test_contract_path_and_virtual_hosted_sigv4(
    mock_s3: tuple[str, _MockS3State], monkeypatch: pytest.MonkeyPatch
) -> None:
    endpoint, state = mock_s3
    # Item 1: Path-style addressing
    path_s3 = _make_adapter(endpoint, addressing_style="path")
    assert path_s3.put_bytes("contract/path.bin", b"hello-path", "application/octet-stream")
    assert path_s3.get_bytes("contract/path.bin") == b"hello-path"

    # Item 2: Virtual-hosted-style addressing with real loopback Host header
    virt_host = f"{_BUCKET}.127.0.0.1"
    real_getaddrinfo = socket.getaddrinfo

    def _patched_getaddrinfo(
        host: Any, port: Any, *args: Any, **kwargs: Any
    ) -> list[Any]:
        if host == virt_host:
            return real_getaddrinfo("127.0.0.1", port, *args, **kwargs)
        return real_getaddrinfo(host, port, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", _patched_getaddrinfo)
    virt_s3 = _make_adapter(endpoint, addressing_style="virtual")
    virt_s3.put_bytes("contract/virt.bin", b"hello-virt", "application/octet-stream")
    assert virt_s3.get_bytes("contract/virt.bin") == b"hello-virt"
    assert any(h.startswith(f"{_BUCKET}.127.0.0.1:") for h in state.seen_hosts)


def test_contract_sigv4_verbs_expiry_missing_and_permissions(
    mock_s3: tuple[str, _MockS3State],
) -> None:
    import httpx

    endpoint, _state = mock_s3
    s3 = _make_adapter(endpoint)

    # Items 3, 4, 5, 6, 7: Valid SigV4 PUT/GET/HEAD/DELETE & tampered signature rejection
    assert s3.health_check().status == "healthy"
    s3.put_bytes(
        "contract/item.json",
        b'{"ok":true}',
        "application/json",
        metadata={"sha256": hashlib.sha256(b'{"ok":true}').hexdigest(), "encrypted": "true"},
    )
    # Item 21: HEAD metadata & Content-Type preservation
    head = s3.head_object("contract/item.json")
    assert head is not None
    assert head["content_length"] == 11
    assert head["content_type"] == "application/json"
    assert head["metadata"]["encrypted"] == "true"

    # Item 22: SHA-256 verification pass & mismatch
    assert (
        s3.get_bytes(
            "contract/item.json",
            expected_sha256=hashlib.sha256(b'{"ok":true}').hexdigest(),
        )
        == b'{"ok":true}'
    )
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        s3.get_bytes("contract/item.json", expected_sha256="f" * 64)

    # Item 3 (tampered sig) & Item 8 (expired presigned URL)
    good_url = s3.presign_url("contract/item.json", method="GET", expires_in=60)
    tampered_url = good_url[:-4] + ("0000" if not good_url.endswith("0000") else "1111")
    expired_url = s3.presign_url(
        "contract/item.json",
        method="GET",
        expires_in=1,
        now=datetime.now(UTC) - timedelta(seconds=30),
    )
    with httpx.Client(timeout=2.0) as client:
        assert client.get(tampered_url).status_code == 403
        assert client.get(expired_url).status_code == 403

    # Item 20: Delete & idempotent duplicate delete
    s3.delete("contract/item.json")
    s3.delete("contract/item.json")
    # Item 10: Missing object handling
    assert s3.head_object("contract/item.json") is None
    with pytest.raises(OSError, match="HTTP_404"):
        s3.get_bytes("contract/item.json")

    # Item 9: Missing bucket handling (HeadBucket distinguishes endpoint vs bucket readiness)
    missing_bucket = _make_adapter(endpoint, bucket="nonexistent-b4-bucket")
    missing_health = missing_bucket.health_check()
    assert missing_health.status == "unavailable"
    assert missing_health.endpoint_available is True
    assert missing_health.bucket_ready is False
    assert missing_health.reason == "bucket_not_found"
    assert missing_bucket.head_object("contract/item.json") is None
    with pytest.raises(OSError, match="HTTP_404"):
        missing_bucket.put_bytes("a.bin", b"x", "application/octet-stream")

    # Item 11 & 23: Permission denied (403) + secret redaction
    bad_creds = _make_adapter(endpoint, ak="AKIAWRONGKEY1234", sk="SUPERSECRET999")
    with pytest.raises(OSError) as exc_info:
        bad_creds.get_bytes("contract/item.json")
    err_msg = str(exc_info.value)
    assert "HTTP_403" in err_msg
    assert "AKIAWRONGKEY1234" not in err_msg
    assert "SUPERSECRET999" not in err_msg
    assert "X-Amz-Signature" not in err_msg


def test_contract_size_limit_multipart_retry_timeout_and_tls(
    mock_s3: tuple[str, _MockS3State], monkeypatch: pytest.MonkeyPatch
) -> None:
    endpoint, state = mock_s3
    # Item 12: Oversized object rejection
    tiny = _make_adapter(endpoint, max_object_bytes=16)
    with pytest.raises(ValueError, match="maximum allowed size"):
        tiny.put_bytes("contract/big.bin", b"x" * 32, "application/octet-stream")

    # Items 13, 14, 15: Multipart initiate, upload parts, complete
    s3 = _make_adapter(endpoint, max_retries=2)
    upload_id = s3.create_multipart_upload(
        "contract/mpu.bin",
        "application/octet-stream",
        metadata={"encrypted": "true"},
    )
    e1 = s3.upload_part("contract/mpu.bin", upload_id, 1, b"part-one-")
    e2 = s3.upload_part("contract/mpu.bin", upload_id, 2, b"part-two")
    s3.complete_multipart_upload("contract/mpu.bin", upload_id, [(2, e2), (1, e1)])
    assert s3.get_bytes("contract/mpu.bin") == b"part-one-part-two"

    # Item 16: Multipart abort & cleanup
    abort_id = s3.create_multipart_upload("contract/abort.bin", "application/octet-stream")
    s3.upload_part("contract/abort.bin", abort_id, 1, b"partial")
    s3.abort_multipart_upload("contract/abort.bin", abort_id)
    assert abort_id in state.aborted_upload_ids
    assert abort_id not in state.multipart_uploads
    assert s3.head_object("contract/abort.bin") is None

    # Item 17: Transient 503 retry recovery
    state.transient_503_remaining = 2
    s3.put_bytes("contract/retry.bin", b"recovered", "application/octet-stream")
    assert s3.get_bytes("contract/retry.bin") == b"recovered"

    # Item 19: Duplicate upload overwrite idempotency
    s3.put_bytes("contract/retry.bin", b"recovered", "application/octet-stream")
    assert s3.get_bytes("contract/retry.bin") == b"recovered"

    # Item 18 & 23: Timeout handling + geobal.storage log redaction
    # (httpx/httpcore loggers are raised to WARNING by ensure_safe_http_client_logging.)
    logged_records: list[tuple[tuple[Any, ...], dict[str, Any]]] = []
    state.delay_seconds = 0.25
    short_s3 = _make_adapter(endpoint, timeout=0.05)
    with (
        pytest.raises(OSError, match="Timeout"),
        monkeypatch.context() as m,
    ):
        import app.adapters.storage as storage_mod

        def _capture(*args: Any, **kwargs: Any) -> None:
            logged_records.append((args, kwargs))

        m.setattr(storage_mod.logger, "warning", _capture)
        short_s3.get_bytes("contract/retry.bin")
    state.delay_seconds = 0.0
    assert logged_records
    serialized_logs = repr(logged_records)
    assert "storage_operation_failed" in serialized_logs
    assert _SK not in serialized_logs
    assert _AK not in serialized_logs
    assert "X-Amz-Signature" not in serialized_logs

    # Item 24: TLS enforcement in staging/production
    with pytest.raises(ValueError, match="https://"):
        Settings(
            geobal_env="staging",
            secret_key="a" * 40,
            storage_backend="s3",
            s3_endpoint_url="http://s3.example.test",
            s3_access_key_id=_AK,
            s3_secret_access_key=_SK,
        )
    with pytest.raises(ValueError, match="S3_VERIFY_TLS"):
        Settings(
            geobal_env="production",
            secret_key="a" * 40,
            storage_backend="s3",
            s3_endpoint_url="https://s3.example.test",
            s3_access_key_id=_AK,
            s3_secret_access_key=_SK,
            s3_verify_tls=False,
        )


# ---------------------------------------------------------------------------
# Workstream F — 16 Off-Host Backup Integrity & Recovery Scenarios
# ---------------------------------------------------------------------------


def test_offhost_backup_happy_path_and_duplicate_reuse(
    mock_s3: tuple[str, _MockS3State], tmp_path: Path
) -> None:
    endpoint, state = mock_s3
    s3 = _make_adapter(endpoint)
    coord = OffHostBackupCoordinator(s3)
    enc, sha, meta, digest = _write_synthetic_backup(tmp_path)

    # Scenario 1: Happy path through all 7 explicit states
    result = coord.execute_offhost_backup(
        enc,
        sha,
        meta,
        restore_verifier=lambda path, m: hashlib.sha256(path.read_bytes()).hexdigest()
        == m["sha256"],
        verify_dir=tmp_path / "verify",
    )
    assert result.state == BackupLifecycleState.RESTORE_VERIFIED
    assert result.state_history == [
        BackupLifecycleState.LOCAL_BACKUP_CREATED,
        BackupLifecycleState.LOCAL_BACKUP_ENCRYPTED,
        BackupLifecycleState.LOCAL_CHECKSUM_VERIFIED,
        BackupLifecycleState.REMOTE_UPLOAD_PENDING,
        BackupLifecycleState.REMOTE_UPLOAD_COMPLETE,
        BackupLifecycleState.REMOTE_OBJECT_VERIFIED,
        BackupLifecycleState.RESTORE_VERIFIED,
    ]
    assert result.off_host_uploaded is True
    assert result.remote_verified is True
    assert result.restore_verified is True
    assert result.local_sha256 == digest
    assert result.remote_sha256 == digest
    puts_after_first = state.put_count

    # Scenario 6: Duplicate upload cleanly reuses verified object & still re-verifies
    dup = coord.execute_offhost_backup(enc, sha, meta, restore_verifier=lambda _p, _m: True)
    assert dup.state == BackupLifecycleState.RESTORE_VERIFIED
    assert dup.duplicate_reused is True
    assert dup.remote_verified is True
    assert dup.restore_verified is True
    assert state.put_count == puts_after_first


def test_offhost_backup_upload_failure_timeout_and_retry(
    mock_s3: tuple[str, _MockS3State], tmp_path: Path
) -> None:
    endpoint, state = mock_s3
    enc, sha, meta, _digest = _write_synthetic_backup(tmp_path)

    # Scenario 2: Upload failure (500) -> FAILED, no false success
    state.fail_put_status = 500
    fail = OffHostBackupCoordinator(_make_adapter(endpoint)).execute_offhost_backup(enc, sha, meta)
    assert fail.state == BackupLifecycleState.FAILED
    assert fail.off_host_uploaded is False
    assert fail.remote_verified is False
    assert fail.restore_verified is False
    state.fail_put_status = None

    # Scenario 3: Timeout during upload -> FAILED, redacted error
    state.delay_seconds = 0.25
    timeout_res = OffHostBackupCoordinator(
        _make_adapter(endpoint, timeout=0.05)
    ).execute_offhost_backup(enc, sha, meta)
    state.delay_seconds = 0.0
    assert timeout_res.state == BackupLifecycleState.FAILED
    assert timeout_res.off_host_uploaded is False
    assert _SK not in (timeout_res.error_summary or "")

    # Scenario 5: Transient 503 retry recovery -> RESTORE_VERIFIED
    state.transient_503_remaining = 2
    retry_res = OffHostBackupCoordinator(
        _make_adapter(endpoint, max_retries=2)
    ).execute_offhost_backup(enc, sha, meta, restore_verifier=lambda _p, _m: True)
    assert retry_res.state == BackupLifecycleState.RESTORE_VERIFIED
    assert retry_res.off_host_uploaded is True
    assert retry_res.remote_verified is True
    assert retry_res.restore_verified is True


def test_offhost_backup_multipart_interruption_aborts_cleanly(
    mock_s3: tuple[str, _MockS3State], tmp_path: Path
) -> None:
    endpoint, state = mock_s3
    # Scenario 4: Interrupted multipart upload cleans up in-flight uploadId
    enc, sha, meta, _digest = _write_synthetic_backup(
        tmp_path,
        name="geobal_mpu_fail.dump.enc",
        payload=b"A" * 1200,
    )
    state.fail_put_part_number = 2
    coord = OffHostBackupCoordinator(
        _make_adapter(endpoint),
        multipart_threshold_bytes=500,
        multipart_chunk_bytes=500,
    )
    res = coord.execute_offhost_backup(enc, sha, meta)
    state.fail_put_part_number = None
    assert res.state == BackupLifecycleState.FAILED
    assert res.multipart_used is True
    assert res.multipart_aborted is True
    assert res.off_host_uploaded is False
    assert res.restore_verified is False
    assert state.multipart_uploads == {}
    assert len(state.aborted_upload_ids) == 1


def test_offhost_backup_integrity_metadata_and_restore_failures(
    mock_s3: tuple[str, _MockS3State], tmp_path: Path
) -> None:
    endpoint, state = mock_s3
    s3 = _make_adapter(endpoint)
    coord = OffHostBackupCoordinator(s3)

    # Scenario 9 (local): Checksum mismatch blocks upload
    bad_enc, bad_sha, bad_meta, _ = _write_synthetic_backup(
        tmp_path, name="local_bad.dump.enc", tamper_checksum=True
    )
    res_local_bad = coord.execute_offhost_backup(bad_enc, bad_sha, bad_meta)
    assert res_local_bad.state == BackupLifecycleState.FAILED
    assert res_local_bad.off_host_uploaded is False

    # Scenario 12: Plaintext backup refused before upload
    plain_enc, plain_sha, plain_meta, _ = _write_synthetic_backup(
        tmp_path, name="plain.dump", encrypted=False
    )
    res_plain = coord.execute_offhost_backup(plain_enc, plain_sha, plain_meta)
    assert res_plain.state == BackupLifecycleState.FAILED
    assert res_plain.off_host_uploaded is False
    assert "unencrypted" in (res_plain.error_summary or "")

    # Scenario 7: Remote object missing during verification
    enc7, sha7, meta7, _ = _write_synthetic_backup(tmp_path, name="missing_obj.dump.enc")
    state.hide_head_for_key_suffix = "missing_obj.dump.enc"
    res7 = coord.execute_offhost_backup(enc7, sha7, meta7)
    state.hide_head_for_key_suffix = None
    assert res7.state == BackupLifecycleState.FAILED
    assert res7.off_host_uploaded is True
    assert res7.remote_verified is False
    assert res7.restore_verified is False

    # Scenario 8: Remote manifest missing during verification
    enc8, sha8, meta8, _ = _write_synthetic_backup(tmp_path, name="missing_meta.dump.enc")
    state.hide_head_for_key_suffix = "missing_meta.dump.enc.meta.json"
    res8 = coord.execute_offhost_backup(enc8, sha8, meta8)
    state.hide_head_for_key_suffix = None
    assert res8.state == BackupLifecycleState.FAILED
    assert res8.remote_verified is False

    # Scenario 10 & 12 (remote): Wrong metadata / encryption metadata mismatch
    enc10, sha10, meta10, _ = _write_synthetic_backup(tmp_path, name="bad_meta.dump.enc")
    state.tamper_head_meta = {"encryption": "none-plaintext"}
    res10 = coord.execute_offhost_backup(enc10, sha10, meta10)
    state.tamper_head_meta = None
    assert res10.state == BackupLifecycleState.FAILED
    assert res10.remote_verified is False
    assert "encryption algorithm mismatch" in (res10.error_summary or "")

    # Scenario 11: Download corruption detected by SHA-256 parity
    enc11, sha11, meta11, _ = _write_synthetic_backup(tmp_path, name="corrupt_get.dump.enc")
    state.corrupt_get_for_suffix = "corrupt_get.dump.enc"
    res11 = coord.execute_offhost_backup(enc11, sha11, meta11)
    state.corrupt_get_for_suffix = None
    assert res11.state == BackupLifecycleState.FAILED
    assert res11.remote_verified is False
    assert "SHA-256 mismatch" in (res11.error_summary or "")

    # Scenario 13: Restore verification failure never marks RESTORE_VERIFIED
    enc13, sha13, meta13, _ = _write_synthetic_backup(tmp_path, name="bad_restore.dump.enc")
    res13 = coord.execute_offhost_backup(
        enc13, sha13, meta13, restore_verifier=lambda _p, _m: False
    )
    assert res13.state == BackupLifecycleState.FAILED
    assert res13.remote_verified is True
    assert res13.restore_verified is False


def test_offhost_backup_retention_prune_failure_and_redaction(
    mock_s3: tuple[str, _MockS3State],
) -> None:
    endpoint, state = mock_s3
    s3 = _make_adapter(endpoint)
    coord = OffHostBackupCoordinator(s3)
    now = datetime(2026, 12, 24, 12, 0, 0, tzinfo=UTC)

    # Scenario 14: Retention boundary (age == 30d kept; age > 30d expired; floor protected)
    entries = [
        {"object_key": "backups/postgres/newest.dump.enc", "created_at": "2026-12-23T12:00:00Z"},
        {"object_key": "backups/postgres/exact30.dump.enc", "created_at": "2026-11-24T12:00:00Z"},
        {"object_key": "backups/postgres/old31.dump.enc", "created_at": "2026-11-23T11:59:59Z"},
    ]
    assert coord.select_expired_backups(
        entries, now=now, retention_days=30, min_retain_count=1
    ) == ["backups/postgres/old31.dump.enc"]
    # Floor protects even old backups when min_retain_count >= total count
    assert (
        coord.select_expired_backups(entries, now=now, retention_days=0, min_retain_count=3) == []
    )

    # Scenario 15: Remote deletion failure reported honestly
    s3.put_bytes("backups/postgres/old31.dump.enc", b"old", "application/octet-stream")
    state.fail_delete_status = 500
    prune_res = coord.prune_expired_backups(["backups/postgres/old31.dump.enc"])
    state.fail_delete_status = None
    assert prune_res.all_deleted is False
    assert prune_res.deleted_keys == []
    assert "backups/postgres/old31.dump.enc" in prune_res.failed_keys
    assert "HTTP_500" in prune_res.failed_keys["backups/postgres/old31.dump.enc"]

    # Scenario 16: Credential & signature redaction helper
    raw_err = (
        f"GET https://bucket.s3.example.test/obj?X-Amz-Credential={_AK}/2026/us-east-1/s3/"
        f"aws4_request&X-Amz-Signature=deadbeef1234 secret={_SK}"
    )
    sanitized = redact_storage_secrets(raw_err)
    assert _AK not in sanitized
    assert _SK not in sanitized
    assert "deadbeef1234" not in sanitized
    assert "https://" not in sanitized


def test_upload_part_etag_normalization_type_and_missing_etag_rejection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Cover standard, quoted, whitespace, missing, empty, non-str, and return-type ETag paths."""
    adapter = _make_adapter("https://s3.example.test")

    def _stub_headers(headers: dict[str, Any]) -> None:
        class _FakeResponse:
            def __init__(self, hdrs: dict[str, Any]) -> None:
                self.headers = hdrs

        def _fake_request(*_args: Any, **_kwargs: Any) -> _FakeResponse:
            return _FakeResponse(headers)

        monkeypatch.setattr(adapter, "_request_with_retry", _fake_request)

    # Scenario 1 & 6: Standard unquoted ETag returns concrete str
    _stub_headers({"etag": "abc123def456"})
    res_plain = adapter.upload_part("contract/etag.bin", "upload-1", 1, b"x")
    assert type(res_plain) is str
    assert res_plain == "abc123def456"

    # Scenario 2 & 6: Quoted ETag normalized with quotes stripped
    _stub_headers({"etag": '"quoted789"'})
    res_quoted = adapter.upload_part("contract/etag.bin", "upload-1", 2, b"y")
    assert type(res_quoted) is str
    assert res_quoted == "quoted789"

    # Scenario 3: Leading/trailing whitespace & quotes stripped cleanly
    monkeypatch.setattr(
        adapter,
        "_request_with_retry",
        lambda *_a, **_kw: httpx.Response(200, headers={"ETag": '  "spaced456"  '}),
    )
    res_ws = adapter.upload_part("contract/etag.bin", "upload-1", 3, b"z")
    assert type(res_ws) is str
    assert res_ws == "spaced456"

    # Scenario 4: Missing ETag raises MissingETag
    monkeypatch.setattr(
        adapter,
        "_request_with_retry",
        lambda *_a, **_kw: httpx.Response(200, headers={}),
    )
    with pytest.raises(OSError, match="MissingETag"):
        adapter.upload_part("contract/etag.bin", "upload-1", 4, b"m")

    # Scenario 5: Empty & quotes-only ETag rejected
    for empty_val in ("", "   ", '""'):
        monkeypatch.setattr(
            adapter,
            "_request_with_retry",
            lambda *_a, _v=empty_val, **_kw: httpx.Response(200, headers={"ETag": _v}),
        )
        with pytest.raises(OSError, match="MissingETag"):
            adapter.upload_part("contract/etag.bin", "upload-1", 5, b"e")

    # Safety guard: unexpected non-str header value is NOT stringified into a fake ETag
    for bad_val in (None, b'"bytes-etag"'):
        _stub_headers({"etag": bad_val})
        with pytest.raises(OSError, match="MissingETag"):
            adapter.upload_part("contract/etag.bin", "upload-1", 6, b"n")
