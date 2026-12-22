"""Object storage adapter with pure-Python S3 SigV4 presigning and safe local storage."""

from __future__ import annotations

import hashlib
import hmac
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol
from urllib.parse import quote, urlencode, urlsplit

import httpx

from app.core.schemas import ComponentHealth, ComponentStatus

_SAFE_KEY_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9/_\-.]{0,511}$")


def validate_object_key(object_key: str) -> str:
    """Reject traversal sequences, leading slashes, backslashes, or unsafe characters."""
    if not object_key or ".." in object_key or "\\" in object_key or object_key.startswith("/"):
        raise ValueError(f"Unsafe object key rejected: {object_key!r}")
    if not _SAFE_KEY_RE.match(object_key):
        raise ValueError(f"Object key contains disallowed characters: {object_key!r}")
    return object_key


def _hmac_sha256(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _signing_key(secret_key: str, date_stamp: str, region: str, service: str = "s3") -> bytes:
    k_date = _hmac_sha256(f"AWS4{secret_key}".encode(), date_stamp)
    k_region = _hmac_sha256(k_date, region)
    k_service = _hmac_sha256(k_region, service)
    return _hmac_sha256(k_service, "aws4_request")


class ObjectStorageBackend(Protocol):
    def health_check(self) -> ComponentHealth: ...
    def put_bytes(self, object_key: str, content: bytes, content_type: str) -> str: ...
    def get_bytes(self, object_key: str) -> bytes: ...
    def delete(self, object_key: str) -> None: ...
    def presign_url(
        self, object_key: str, method: str = "GET", expires_in: int = 900
    ) -> str: ...


class S3ObjectStorageAdapter:
    """Zero-bloat S3-compatible adapter (MinIO / AWS S3 / R2) using pure-Python AWS SigV4."""

    def __init__(
        self,
        endpoint_url: str,
        region: str,
        bucket: str,
        access_key_id: str,
        secret_access_key: str,
        timeout_seconds: float = 3.0,
    ) -> None:
        self.endpoint_url = endpoint_url.rstrip("/")
        self.region = region
        self.bucket = bucket
        self.access_key_id = access_key_id
        self.secret_access_key = secret_access_key
        self.timeout_seconds = timeout_seconds

    def presign_url(self, object_key: str, method: str = "GET", expires_in: int = 900) -> str:
        safe_key = validate_object_key(object_key)
        verb = method.upper()
        if verb not in {"GET", "PUT", "HEAD", "DELETE"}:
            raise ValueError(f"Unsupported presign method: {method}")
        if expires_in < 1 or expires_in > 3600:
            raise ValueError("expires_in must be between 1 and 3600 seconds")

        now = datetime.now(UTC)
        amz_date = now.strftime("%Y%m%dT%H%M%SZ")
        date_stamp = now.strftime("%Y%m%d")
        parsed = urlsplit(self.endpoint_url)
        host = parsed.netloc
        canonical_uri = f"/{quote(self.bucket, safe='')}/{quote(safe_key, safe='/')}"
        credential_scope = f"{date_stamp}/{self.region}/s3/aws4_request"

        query_params = [
            ("X-Amz-Algorithm", "AWS4-HMAC-SHA256"),
            ("X-Amz-Credential", f"{self.access_key_id}/{credential_scope}"),
            ("X-Amz-Date", amz_date),
            ("X-Amz-Expires", str(expires_in)),
            ("X-Amz-SignedHeaders", "host"),
        ]
        canonical_querystring = urlencode(sorted(query_params), quote_via=quote)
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
            f"{self.endpoint_url}{canonical_uri}"
            f"?{canonical_querystring}&X-Amz-Signature={signature}"
        )

    def health_check(self) -> ComponentHealth:
        if not self.access_key_id or not self.secret_access_key:
            return ComponentHealth(
                status=ComponentStatus.UNAVAILABLE, detail="s3 credentials not configured"
            )
        probe_url = self.presign_url(".healthprobe", method="HEAD", expires_in=60)
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.head(probe_url)
            if response.status_code in {200, 404}:
                return ComponentHealth(status=ComponentStatus.HEALTHY, detail="s3 bucket reachable")
            return ComponentHealth(
                status=ComponentStatus.UNAVAILABLE,
                detail=f"s3 probe returned HTTP {response.status_code}",
            )
        except httpx.HTTPError as exc:
            return ComponentHealth(status=ComponentStatus.UNAVAILABLE, detail=str(exc))

    def put_bytes(self, object_key: str, content: bytes, content_type: str) -> str:
        safe_key = validate_object_key(object_key)
        url = self.presign_url(safe_key, method="PUT", expires_in=120)
        with httpx.Client(timeout=self.timeout_seconds) as client:
            response = client.put(url, content=content, headers={"Content-Type": content_type})
            response.raise_for_status()
        return safe_key

    def get_bytes(self, object_key: str) -> bytes:
        safe_key = validate_object_key(object_key)
        url = self.presign_url(safe_key, method="GET", expires_in=120)
        with httpx.Client(timeout=self.timeout_seconds) as client:
            response = client.get(url)
            response.raise_for_status()
            return response.content

    def delete(self, object_key: str) -> None:
        safe_key = validate_object_key(object_key)
        url = self.presign_url(safe_key, method="DELETE", expires_in=120)
        with httpx.Client(timeout=self.timeout_seconds) as client:
            response = client.delete(url)
            if response.status_code not in {200, 204, 404}:
                response.raise_for_status()


class LocalFilesystemStorageAdapter:
    """Contained local directory object store for dev/tests (never exposed publicly)."""

    def __init__(self, base_dir: str | Path, healthy: bool = True) -> None:
        self.base_dir = Path(base_dir).resolve()
        self.healthy = healthy
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_safe_path(self, object_key: str) -> Path:
        safe_key = validate_object_key(object_key)
        target = (self.base_dir / safe_key).resolve()
        if not target.is_relative_to(self.base_dir):
            raise ValueError("Resolved storage path escaped base directory")
        return target

    def health_check(self) -> ComponentHealth:
        if self.healthy and self.base_dir.exists() and self.base_dir.is_dir():
            return ComponentHealth(status=ComponentStatus.HEALTHY, detail="local storage ok")
        return ComponentHealth(
            status=ComponentStatus.UNAVAILABLE, detail="local storage unavailable"
        )

    def put_bytes(self, object_key: str, content: bytes, content_type: str) -> str:
        _ = content_type
        safe_key = validate_object_key(object_key)
        target = self._resolve_safe_path(safe_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return safe_key

    def get_bytes(self, object_key: str) -> bytes:
        target = self._resolve_safe_path(object_key)
        return target.read_bytes()

    def delete(self, object_key: str) -> None:
        target = self._resolve_safe_path(object_key)
        if target.exists():
            target.unlink()

    def presign_url(self, object_key: str, method: str = "GET", expires_in: int = 900) -> str:
        safe_key = validate_object_key(object_key)
        return f"local://{safe_key}?method={method.upper()}&expires_in={expires_in}"
