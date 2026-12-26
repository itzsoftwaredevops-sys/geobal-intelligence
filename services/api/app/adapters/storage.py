"""Object storage adapter with pure-Python S3 SigV4 presigning and safe local storage."""

from __future__ import annotations

import hashlib
import hmac
import logging
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, Protocol
from urllib.parse import quote, urlencode, urlsplit
from xml.sax.saxutils import escape as xml_escape

import httpx

from app.core.logging import ensure_safe_http_client_logging
from app.core.schemas import ComponentHealth, ComponentStatus

logger = logging.getLogger("geobal.storage")

_SAFE_KEY_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9/_\-.]{0,511}$")
_SAFE_BUCKET_RE = re.compile(r"^[a-z0-9][a-z0-9.\-]{1,61}[a-z0-9]$")
_SAFE_META_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9_\-]{0,63}$")
_UPLOAD_ID_XML_RE = re.compile(r"<UploadId>([^<]{1,512})</UploadId>")
_RETRYABLE_STATUSES = frozenset({429, 500, 502, 503, 504})
AddressingStyle = Literal["path", "virtual"]


def validate_object_key(object_key: str) -> str:
    """Reject traversal sequences, control chars, double slashes, or unsafe characters."""
    if (
        not object_key
        or len(object_key) > 512
        or "\x00" in object_key
        or any(ord(ch) < 32 for ch in object_key)
        or ".." in object_key
        or "//" in object_key
        or "\\" in object_key
        or object_key.startswith("/")
    ):
        raise ValueError(f"Unsafe object key rejected: {object_key!r}")
    if not _SAFE_KEY_RE.match(object_key):
        raise ValueError(f"Object key contains disallowed characters: {object_key!r}")
    return object_key


def validate_bucket_name(bucket: str) -> str:
    """Validate S3 DNS-compatible bucket name."""
    if not bucket or ".." in bucket or not _SAFE_BUCKET_RE.match(bucket):
        raise ValueError(f"Invalid S3 bucket name: {bucket!r}")
    return bucket


def _validate_metadata(metadata: dict[str, str] | None) -> dict[str, str]:
    if not metadata:
        return {}
    sanitized: dict[str, str] = {}
    for raw_key, raw_val in metadata.items():
        key = raw_key.strip().lower()
        if not _SAFE_META_KEY_RE.match(key):
            raise ValueError(f"Invalid object metadata key: {raw_key!r}")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw_val):
            raise ValueError(f"Invalid control character in metadata value for {key!r}")
        sanitized[key] = raw_val
    return sanitized


def _validate_upload_id(upload_id: str) -> str:
    if (
        not upload_id
        or len(upload_id) > 512
        or any(ord(ch) < 32 or ord(ch) == 127 for ch in upload_id)
    ):
        raise ValueError("Invalid multipart upload_id")
    return upload_id


def _hmac_sha256(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _signing_key(secret_key: str, date_stamp: str, region: str, service: str = "s3") -> bytes:
    k_date = _hmac_sha256(f"AWS4{secret_key}".encode(), date_stamp)
    k_region = _hmac_sha256(k_date, region)
    k_service = _hmac_sha256(k_region, service)
    return _hmac_sha256(k_service, "aws4_request")


class ObjectStorageBackend(Protocol):
    def health_check(self) -> ComponentHealth: ...
    def put_bytes(
        self,
        object_key: str,
        content: bytes,
        content_type: str,
        *,
        metadata: dict[str, str] | None = None,
    ) -> str: ...
    def get_bytes(
        self,
        object_key: str,
        *,
        expected_sha256: str | None = None,
        max_bytes: int | None = None,
    ) -> bytes: ...
    def head_object(self, object_key: str) -> dict[str, Any] | None: ...
    def delete(self, object_key: str) -> None: ...
    def presign_url(
        self, object_key: str, method: str = "GET", expires_in: int = 900
    ) -> str: ...


class S3ObjectStorageAdapter:
    """Zero-bloat S3-compatible adapter (AWS S3 / R2 / B2 / RustFS) using pure-Python AWS SigV4."""

    def __init__(
        self,
        endpoint_url: str,
        region: str,
        bucket: str,
        access_key_id: str,
        secret_access_key: str,
        timeout_seconds: float = 3.0,
        addressing_style: AddressingStyle = "path",
        verify_tls: bool = True,
        max_object_bytes: int = 50 * 1024 * 1024,
        max_retries: int = 0,
        retry_backoff_seconds: float = 0.05,
    ) -> None:
        if addressing_style not in {"path", "virtual"}:
            raise ValueError(f"Unsupported S3 addressing style: {addressing_style!r}")
        if max_retries < 0:
            raise ValueError("max_retries must be >= 0")
        if retry_backoff_seconds < 0:
            raise ValueError("retry_backoff_seconds must be >= 0")
        self.endpoint_url = endpoint_url.rstrip("/")
        self.region = region
        self.bucket = validate_bucket_name(bucket)
        self.access_key_id = access_key_id
        self.secret_access_key = secret_access_key
        self.timeout_seconds = timeout_seconds
        self.addressing_style: AddressingStyle = addressing_style
        self.verify_tls = verify_tls
        self.max_object_bytes = max_object_bytes
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds
        ensure_safe_http_client_logging()

    def _endpoint_target(self, safe_key: str) -> tuple[str, str, str]:
        parsed = urlsplit(self.endpoint_url)
        if not parsed.scheme or not parsed.netloc:
            raise ValueError("S3 endpoint_url must include scheme and host")
        encoded_key = quote(safe_key, safe="/-_.~")
        if self.addressing_style == "virtual":
            host = f"{self.bucket}.{parsed.netloc}"
            base_url = f"{parsed.scheme}://{host}"
            canonical_uri = f"/{encoded_key}"
        else:
            host = parsed.netloc
            base_url = f"{parsed.scheme}://{host}{parsed.path.rstrip('/')}"
            canonical_uri = f"/{quote(self.bucket, safe='-_.~')}/{encoded_key}"
        return base_url, host, canonical_uri

    def _bucket_target(self) -> tuple[str, str, str]:
        parsed = urlsplit(self.endpoint_url)
        if not parsed.scheme or not parsed.netloc:
            raise ValueError("S3 endpoint_url must include scheme and host")
        if self.addressing_style == "virtual":
            host = f"{self.bucket}.{parsed.netloc}"
            base_url = f"{parsed.scheme}://{host}"
            canonical_uri = "/"
        else:
            host = parsed.netloc
            base_url = f"{parsed.scheme}://{host}{parsed.path.rstrip('/')}"
            canonical_uri = f"/{quote(self.bucket, safe='-_.~')}"
        return base_url, host, canonical_uri

    def _sign_target_request(
        self,
        verb: str,
        base_url: str,
        host: str,
        canonical_uri: str,
        expires_in: int = 900,
        *,
        extra_query_params: list[tuple[str, str]] | None = None,
        now: datetime | None = None,
    ) -> str:
        if expires_in < 1 or expires_in > 3600:
            raise ValueError("expires_in must be between 1 and 3600 seconds")

        ts = now.astimezone(UTC) if now is not None else datetime.now(UTC)
        amz_date = ts.strftime("%Y%m%dT%H%M%SZ")
        date_stamp = ts.strftime("%Y%m%d")
        credential_scope = f"{date_stamp}/{self.region}/s3/aws4_request"

        query_params = [
            ("X-Amz-Algorithm", "AWS4-HMAC-SHA256"),
            ("X-Amz-Credential", f"{self.access_key_id}/{credential_scope}"),
            ("X-Amz-Date", amz_date),
            ("X-Amz-Expires", str(expires_in)),
            ("X-Amz-SignedHeaders", "host"),
        ]
        if extra_query_params:
            query_params.extend(extra_query_params)
        canonical_querystring = urlencode(sorted(query_params), quote_via=quote, safe="-_.~")
        canonical_headers = f"host:{host}\n"
        canonical_request = "\n".join(
            [
                verb,
                canonical_uri,
                canonical_querystring,
                canonical_headers,
                "host",
                "UNSIGNED-PAYLOAD",
            ]
        )
        string_to_sign = "\n".join(
            [
                "AWS4-HMAC-SHA256",
                amz_date,
                credential_scope,
                hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
            ]
        )
        key = _signing_key(self.secret_access_key, date_stamp, self.region)
        signature = hmac.new(key, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
        return (
            f"{base_url}{canonical_uri}"
            f"?{canonical_querystring}&X-Amz-Signature={signature}"
        )

    def _presign_request(
        self,
        method: str,
        safe_key: str,
        expires_in: int = 900,
        *,
        extra_query_params: list[tuple[str, str]] | None = None,
        now: datetime | None = None,
    ) -> str:
        verb = method.upper()
        if verb not in {"GET", "PUT", "HEAD", "DELETE", "POST"}:
            raise ValueError(f"Unsupported presign method: {method}")
        base_url, host, canonical_uri = self._endpoint_target(safe_key)
        return self._sign_target_request(
            verb,
            base_url,
            host,
            canonical_uri,
            expires_in=expires_in,
            extra_query_params=extra_query_params,
            now=now,
        )

    def _presign_bucket_request(
        self,
        method: str = "HEAD",
        expires_in: int = 60,
        *,
        now: datetime | None = None,
    ) -> str:
        verb = method.upper()
        if verb != "HEAD":
            raise ValueError(f"Unsupported bucket probe method: {method}")
        base_url, host, canonical_uri = self._bucket_target()
        return self._sign_target_request(
            verb,
            base_url,
            host,
            canonical_uri,
            expires_in=expires_in,
            now=now,
        )

    def presign_url(
        self,
        object_key: str,
        method: str = "GET",
        expires_in: int = 900,
        *,
        now: datetime | None = None,
    ) -> str:
        safe_key = validate_object_key(object_key)
        verb = method.upper()
        if verb not in {"GET", "PUT", "HEAD", "DELETE"}:
            raise ValueError(f"Unsupported presign method: {method}")
        return self._presign_request(verb, safe_key, expires_in=expires_in, now=now)

    def _log_and_raise_storage_error(self, operation: str, err_type: str) -> None:
        logger.warning(
            "storage_operation_failed",
            extra={"extra_fields": {"operation": operation, "error_type": err_type}},
        )
        raise OSError(f"s3 {operation} failed ({err_type})") from None

    def _request_with_retry(
        self,
        operation: str,
        request_fn: Callable[[httpx.Client], httpx.Response],
        *,
        allowed_statuses: set[int] | None = None,
    ) -> httpx.Response:
        attempts = self.max_retries + 1
        last_err_type = "UnknownError"
        with httpx.Client(
            timeout=self.timeout_seconds,
            verify=self.verify_tls,
            follow_redirects=False,
        ) as client:
            for attempt in range(attempts):
                try:
                    response = request_fn(client)
                    if allowed_statuses and response.status_code in allowed_statuses:
                        return response
                    if 200 <= response.status_code < 300:
                        return response
                    if (
                        response.status_code in _RETRYABLE_STATUSES
                        and attempt < attempts - 1
                    ):
                        if self.retry_backoff_seconds > 0:
                            time.sleep(self.retry_backoff_seconds * (2**attempt))
                        last_err_type = f"HTTP_{response.status_code}"
                        continue
                    response.raise_for_status()
                    return response
                except httpx.HTTPStatusError as exc:
                    last_err_type = f"HTTP_{exc.response.status_code}"
                    break
                except (
                    httpx.TimeoutException,
                    httpx.ConnectError,
                    httpx.RemoteProtocolError,
                ) as exc:
                    last_err_type = type(exc).__name__
                    if attempt < attempts - 1:
                        if self.retry_backoff_seconds > 0:
                            time.sleep(self.retry_backoff_seconds * (2**attempt))
                        continue
                    break
                except httpx.HTTPError as exc:
                    last_err_type = type(exc).__name__
                    break
        self._log_and_raise_storage_error(operation, last_err_type)
        raise AssertionError("unreachable")  # pragma: no cover

    def health_check(self) -> ComponentHealth:
        """Probe endpoint availability and bucket readiness separately via S3 HeadBucket."""
        if not self.access_key_id or not self.secret_access_key:
            return ComponentHealth(
                status=ComponentStatus.UNAVAILABLE,
                detail="s3 credentials not configured",
                endpoint_available=None,
                bucket_ready=False,
                reason="credentials_not_configured",
            )
        probe_url = self._presign_bucket_request(method="HEAD", expires_in=60)
        try:
            with httpx.Client(
                timeout=self.timeout_seconds,
                verify=self.verify_tls,
                follow_redirects=False,
            ) as client:
                response = client.head(probe_url)
        except httpx.TimeoutException as exc:
            # Never emit str(exc): httpx error messages may include presigned URL/signature.
            return ComponentHealth(
                status=ComponentStatus.UNAVAILABLE,
                detail=f"s3 endpoint timeout ({type(exc).__name__})",
                endpoint_available=False,
                bucket_ready=False,
                reason="endpoint_timeout",
            )
        except (httpx.ConnectError, httpx.NetworkError) as exc:
            return ComponentHealth(
                status=ComponentStatus.UNAVAILABLE,
                detail=f"s3 endpoint unreachable ({type(exc).__name__})",
                endpoint_available=False,
                bucket_ready=False,
                reason="endpoint_unreachable",
            )
        except (httpx.ProtocolError, httpx.DecodingError) as exc:
            return ComponentHealth(
                status=ComponentStatus.UNAVAILABLE,
                detail=f"s3 malformed provider response ({type(exc).__name__})",
                endpoint_available=False,
                bucket_ready=False,
                reason="malformed_response",
            )
        except httpx.HTTPError as exc:
            return ComponentHealth(
                status=ComponentStatus.UNAVAILABLE,
                detail=f"s3 probe failed ({type(exc).__name__})",
                endpoint_available=False,
                bucket_ready=False,
                reason="transport_error",
            )

        code = response.status_code
        if code == 200:
            return ComponentHealth(
                status=ComponentStatus.HEALTHY,
                detail="s3 endpoint reachable and bucket ready",
                endpoint_available=True,
                bucket_ready=True,
                reason="bucket_ready",
            )
        if code == 404:
            return ComponentHealth(
                status=ComponentStatus.UNAVAILABLE,
                detail="s3 endpoint reachable but bucket not found (HTTP 404)",
                endpoint_available=True,
                bucket_ready=False,
                reason="bucket_not_found",
            )
        if code == 401:
            return ComponentHealth(
                status=ComponentStatus.UNAVAILABLE,
                detail="s3 authentication failed (HTTP 401)",
                endpoint_available=True,
                bucket_ready=False,
                reason="authentication_failed",
            )
        if code == 403:
            return ComponentHealth(
                status=ComponentStatus.UNAVAILABLE,
                detail="s3 access denied or invalid credentials (HTTP 403)",
                endpoint_available=True,
                bucket_ready=False,
                reason="access_denied",
            )
        if 500 <= code <= 599:
            return ComponentHealth(
                status=ComponentStatus.UNAVAILABLE,
                detail=f"s3 service error (HTTP {code})",
                endpoint_available=False,
                bucket_ready=False,
                reason="server_error",
            )
        if 400 <= code <= 499:
            return ComponentHealth(
                status=ComponentStatus.UNAVAILABLE,
                detail=f"s3 bucket probe rejected (HTTP {code})",
                endpoint_available=True,
                bucket_ready=False,
                reason="unexpected_client_error",
            )
        return ComponentHealth(
            status=ComponentStatus.UNAVAILABLE,
            detail=f"s3 bucket probe returned unexpected HTTP {code}",
            endpoint_available=True,
            bucket_ready=False,
            reason="unexpected_response",
        )

    def head_object(self, object_key: str) -> dict[str, Any] | None:
        safe_key = validate_object_key(object_key)
        response = self._request_with_retry(
            "head_object",
            lambda client: client.head(self.presign_url(safe_key, method="HEAD", expires_in=120)),
            allowed_statuses={200, 404},
        )
        if response.status_code == 404:
            return None
        meta = {
            k[11:].lower(): v
            for k, v in response.headers.items()
            if k.lower().startswith("x-amz-meta-")
        }
        raw_len = response.headers.get("content-length", "0")
        try:
            content_length = int(raw_len)
        except ValueError:
            content_length = 0
        return {
            "content_length": content_length,
            "content_type": response.headers.get("content-type", ""),
            "etag": response.headers.get("etag", "").strip('"'),
            "metadata": meta,
        }

    def put_bytes(
        self,
        object_key: str,
        content: bytes,
        content_type: str,
        *,
        metadata: dict[str, str] | None = None,
    ) -> str:
        safe_key = validate_object_key(object_key)
        if not content_type or not content_type.strip():
            raise ValueError("content_type must be non-empty")
        if len(content) > self.max_object_bytes:
            raise ValueError(f"Object exceeds maximum allowed size ({self.max_object_bytes} bytes)")
        clean_meta = _validate_metadata(metadata)
        headers = {"Content-Type": content_type.strip()}
        for k, v in clean_meta.items():
            headers[f"x-amz-meta-{k}"] = v
        self._request_with_retry(
            "put_bytes",
            lambda client: client.put(
                self.presign_url(safe_key, method="PUT", expires_in=120),
                content=content,
                headers=headers,
            ),
        )
        return safe_key

    def get_bytes(
        self,
        object_key: str,
        *,
        expected_sha256: str | None = None,
        max_bytes: int | None = None,
    ) -> bytes:
        safe_key = validate_object_key(object_key)
        effective_max = (
            self.max_object_bytes if max_bytes is None else min(max_bytes, self.max_object_bytes)
        )
        if (
            isinstance(effective_max, bool)
            or not isinstance(effective_max, int)
            or effective_max < 1
        ):
            raise ValueError("max_bytes must be a positive integer")

        attempts = self.max_retries + 1
        last_err_type = "UnknownError"
        with httpx.Client(
            timeout=self.timeout_seconds,
            verify=self.verify_tls,
            follow_redirects=False,
        ) as client:
            for attempt in range(attempts):
                try:
                    url = self.presign_url(safe_key, method="GET", expires_in=120)
                    with client.stream("GET", url) as response:
                        if response.status_code in _RETRYABLE_STATUSES and attempt < attempts - 1:
                            if self.retry_backoff_seconds > 0:
                                time.sleep(self.retry_backoff_seconds * (2**attempt))
                            last_err_type = f"HTTP_{response.status_code}"
                            continue
                        if not (200 <= response.status_code < 300):
                            response.raise_for_status()

                        declared_len: int | None = None
                        raw_cl = response.headers.get("content-length")
                        if raw_cl is not None:
                            stripped_cl = raw_cl.strip()
                            if stripped_cl.isascii() and stripped_cl.isdigit():
                                declared_len = int(stripped_cl, 10)
                                if declared_len > effective_max:
                                    raise ValueError(
                                        f"Object exceeds maximum allowed size "
                                        f"({effective_max} bytes)"
                                    )

                        chunks: list[bytes] = []
                        digest = hashlib.sha256()
                        total = 0
                        for chunk in response.iter_bytes(chunk_size=65536):
                            total += len(chunk)
                            if total > effective_max:
                                raise ValueError(
                                    f"Streamed object exceeds maximum allowed size "
                                    f"({effective_max} bytes)"
                                )
                            digest.update(chunk)
                            chunks.append(chunk)

                        if declared_len is not None and total != declared_len:
                            raise ValueError(
                                "Downloaded object truncated or Content-Length mismatch"
                            )

                        actual_sha = digest.hexdigest().lower()
                        if expected_sha256 is not None:
                            exp_norm = expected_sha256.strip().lower()
                            if not hmac.compare_digest(actual_sha, exp_norm):
                                raise ValueError("Downloaded object SHA-256 mismatch")

                        return b"".join(chunks)
                except ValueError:
                    raise
                except httpx.HTTPStatusError as exc:
                    last_err_type = f"HTTP_{exc.response.status_code}"
                    break
                except (
                    httpx.TimeoutException,
                    httpx.ConnectError,
                    httpx.RemoteProtocolError,
                ) as exc:
                    last_err_type = type(exc).__name__
                    if attempt < attempts - 1:
                        if self.retry_backoff_seconds > 0:
                            time.sleep(self.retry_backoff_seconds * (2**attempt))
                        continue
                    break
                except httpx.HTTPError as exc:
                    last_err_type = type(exc).__name__
                    break
        self._log_and_raise_storage_error("get_bytes", last_err_type)
        raise AssertionError("unreachable")  # pragma: no cover

    def delete(self, object_key: str) -> None:
        safe_key = validate_object_key(object_key)
        self._request_with_retry(
            "delete",
            lambda client: client.delete(
                self.presign_url(safe_key, method="DELETE", expires_in=120)
            ),
            allowed_statuses={200, 204, 404},
        )

    def create_multipart_upload(
        self,
        object_key: str,
        content_type: str,
        *,
        metadata: dict[str, str] | None = None,
    ) -> str:
        safe_key = validate_object_key(object_key)
        if not content_type or not content_type.strip():
            raise ValueError("content_type must be non-empty")
        clean_meta = _validate_metadata(metadata)
        headers = {"Content-Type": content_type.strip()}
        for k, v in clean_meta.items():
            headers[f"x-amz-meta-{k}"] = v
        response = self._request_with_retry(
            "create_multipart_upload",
            lambda client: client.post(
                self._presign_request(
                    "POST",
                    safe_key,
                    expires_in=120,
                    extra_query_params=[("uploads", "")],
                ),
                headers=headers,
            ),
        )
        match = _UPLOAD_ID_XML_RE.search(response.text)
        if not match:
            self._log_and_raise_storage_error("create_multipart_upload", "MissingUploadId")
            raise AssertionError("unreachable")  # pragma: no cover
        return _validate_upload_id(match.group(1).strip())

    def upload_part(
        self,
        object_key: str,
        upload_id: str,
        part_number: int,
        content: bytes,
    ) -> str:
        safe_key = validate_object_key(object_key)
        safe_upload_id = _validate_upload_id(upload_id)
        if part_number < 1 or part_number > 10000:
            raise ValueError("part_number must be between 1 and 10000")
        if len(content) > self.max_object_bytes:
            raise ValueError(f"Part exceeds maximum allowed size ({self.max_object_bytes} bytes)")
        response = self._request_with_retry(
            "upload_part",
            lambda client: client.put(
                self._presign_request(
                    "PUT",
                    safe_key,
                    expires_in=120,
                    extra_query_params=[
                        ("partNumber", str(part_number)),
                        ("uploadId", safe_upload_id),
                    ],
                ),
                content=content,
            ),
        )
        raw_etag = response.headers.get("etag", "")
        etag = raw_etag.strip().strip('"') if isinstance(raw_etag, str) else ""
        if not etag:
            self._log_and_raise_storage_error("upload_part", "MissingETag")
        return etag

    def complete_multipart_upload(
        self,
        object_key: str,
        upload_id: str,
        parts: list[tuple[int, str]],
    ) -> str:
        safe_key = validate_object_key(object_key)
        safe_upload_id = _validate_upload_id(upload_id)
        if not parts:
            raise ValueError("parts must be non-empty")
        xml_parts = [
            f"<Part><PartNumber>{int(part_num)}</PartNumber>"
            f"<ETag>&quot;{xml_escape(etag.strip().strip(chr(34)))}&quot;</ETag></Part>"
            for part_num, etag in sorted(parts, key=lambda item: item[0])
        ]
        payload = (
            "<CompleteMultipartUpload>"
            + "".join(xml_parts)
            + "</CompleteMultipartUpload>"
        ).encode("utf-8")
        self._request_with_retry(
            "complete_multipart_upload",
            lambda client: client.post(
                self._presign_request(
                    "POST",
                    safe_key,
                    expires_in=120,
                    extra_query_params=[("uploadId", safe_upload_id)],
                ),
                content=payload,
                headers={"Content-Type": "application/xml"},
            ),
        )
        return safe_key

    def abort_multipart_upload(self, object_key: str, upload_id: str) -> None:
        safe_key = validate_object_key(object_key)
        safe_upload_id = _validate_upload_id(upload_id)
        self._request_with_retry(
            "abort_multipart_upload",
            lambda client: client.delete(
                self._presign_request(
                    "DELETE",
                    safe_key,
                    expires_in=120,
                    extra_query_params=[("uploadId", safe_upload_id)],
                )
            ),
            allowed_statuses={200, 204, 404},
        )


class LocalFilesystemStorageAdapter:
    """Contained local directory object store for dev/tests (never exposed publicly)."""

    def __init__(
        self,
        base_dir: str | Path,
        healthy: bool = True,
        *,
        max_object_bytes: int = 50 * 1024 * 1024,
    ) -> None:
        self.base_dir = Path(base_dir).resolve()
        self.healthy = healthy
        self.max_object_bytes = max_object_bytes
        self._metadata: dict[str, tuple[str, dict[str, str]]] = {}
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_safe_path(self, object_key: str) -> Path:
        safe_key = validate_object_key(object_key)
        target = (self.base_dir / safe_key).resolve()
        if not target.is_relative_to(self.base_dir):
            raise ValueError("Resolved storage path escaped base directory")
        return target

    def health_check(self) -> ComponentHealth:
        if self.healthy and self.base_dir.exists() and self.base_dir.is_dir():
            return ComponentHealth(
                status=ComponentStatus.HEALTHY,
                detail="local storage ok",
                endpoint_available=True,
                bucket_ready=True,
                reason="local_storage_ready",
            )
        return ComponentHealth(
            status=ComponentStatus.UNAVAILABLE,
            detail="local storage unavailable",
            endpoint_available=False,
            bucket_ready=False,
            reason="local_storage_unavailable",
        )

    def head_object(self, object_key: str) -> dict[str, Any] | None:
        safe_key = validate_object_key(object_key)
        target = self._resolve_safe_path(safe_key)
        if not target.exists():
            return None
        data = target.read_bytes()
        content_type, meta = self._metadata.get(safe_key, ("application/octet-stream", {}))
        return {
            "content_length": len(data),
            "content_type": content_type,
            "etag": hashlib.sha256(data).hexdigest(),
            "metadata": dict(meta),
        }

    def put_bytes(
        self,
        object_key: str,
        content: bytes,
        content_type: str,
        *,
        metadata: dict[str, str] | None = None,
    ) -> str:
        safe_key = validate_object_key(object_key)
        clean_meta = _validate_metadata(metadata)
        target = self._resolve_safe_path(safe_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        self._metadata[safe_key] = (content_type.strip(), clean_meta)
        return safe_key

    def get_bytes(
        self,
        object_key: str,
        *,
        expected_sha256: str | None = None,
        max_bytes: int | None = None,
    ) -> bytes:
        target = self._resolve_safe_path(object_key)
        effective_max = (
            self.max_object_bytes if max_bytes is None else min(max_bytes, self.max_object_bytes)
        )
        if (
            isinstance(effective_max, bool)
            or not isinstance(effective_max, int)
            or effective_max < 1
        ):
            raise ValueError("max_bytes must be a positive integer")
        if target.stat().st_size > effective_max:
            raise ValueError(f"Object exceeds maximum allowed size ({effective_max} bytes)")
        chunks: list[bytes] = []
        digest = hashlib.sha256()
        total = 0
        with target.open("rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                total += len(chunk)
                if total > effective_max:
                    raise ValueError(
                        f"Streamed object exceeds maximum allowed size ({effective_max} bytes)"
                    )
                digest.update(chunk)
                chunks.append(chunk)
        if expected_sha256 is not None:
            actual = digest.hexdigest().lower()
            if not hmac.compare_digest(actual, expected_sha256.strip().lower()):
                raise ValueError("Downloaded object SHA-256 mismatch")
        return b"".join(chunks)

    def delete(self, object_key: str) -> None:
        safe_key = validate_object_key(object_key)
        target = self._resolve_safe_path(safe_key)
        if target.exists():
            target.unlink()
        self._metadata.pop(safe_key, None)

    def presign_url(self, object_key: str, method: str = "GET", expires_in: int = 900) -> str:
        safe_key = validate_object_key(object_key)
        return f"local://{safe_key}?method={method.upper()}&expires_in={expires_in}"
