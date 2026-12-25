"""Structured JSON logging with request correlation and sensitive-field redaction."""

from __future__ import annotations

import contextvars
import json
import logging
import re
import sys
from datetime import UTC, datetime
from typing import Any

request_id_ctx: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "request_id", default=None
)

_SENSITIVE_QUERY_RE = re.compile(
    r"(?i)(?P<prefix>(?:^|[?&;,\s]|%26|%3f))"
    r"(?P<name>x-amz-signature|x-amz-credential|x-amz-security-token|x-amz-signedheaders|"
    r"awsaccesskeyid|signature|x-goog-signature|x-goog-credential|"
    r"access_token|refresh_token|token|auth|authorization|sig|secret|key|passphrase|password)"
    r"(?P<sep>=|%3d)"
    r"(?:(?!&|%26|;|[\s'\"<>)\]]).)*"
)
_AUTH_HEADER_RE = re.compile(
    r"(?i)\b(authorization\s*:\s*)(?:(?:bearer|basic|aws4-hmac-sha256|token)\s+)?[^\r\n,;'\"]+"
)
_AKIA_RE = re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{8,}\b")
_URI_CRED_RE = re.compile(r"(?i)\b(rediss?|postgresql(?:\+\w+)?)://[^@\s'\"]+@")

_SENSITIVE_KEYS = frozenset(
    {
        "password",
        "password_hash",
        "secret",
        "secret_key",
        "s3_secret_access_key",
        "authorization",
        "cookie",
        "set-cookie",
        "token",
        "access_token",
        "refresh_token",
        "mfa_secret",
        "mfa_secret_encrypted",
        "presigned_url",
        "object_key",
        "pending_object_keys",
        "failed_object_keys",
        "raw_payload",
        "payload",
        "email",
        "phone_number",
        "latitude",
        "longitude",
        "gps",
        "location",
        "centroid",
        "boundary",
    }
)


def redact_presigned_urls(text: str) -> str:
    """Case-insensitively redact presigned URL auth parameters, headers, and access key IDs."""
    redacted = _SENSITIVE_QUERY_RE.sub(
        lambda m: f"{m.group('prefix')}{m.group('name')}{m.group('sep')}[REDACTED]",
        text,
    )
    redacted = _AUTH_HEADER_RE.sub(r"\1[REDACTED]", redacted)
    redacted = _URI_CRED_RE.sub(r"\1://[REDACTED]@", redacted)
    redacted = _AKIA_RE.sub("[REDACTED_KEY_ID]", redacted)
    return redacted


def ensure_safe_http_client_logging() -> None:
    """Raise httpx/httpcore loggers to WARNING so INFO logs never emit full presigned URLs."""
    for logger_name in ("httpx", "httpcore"):
        http_logger = logging.getLogger(logger_name)
        http_logger.disabled = False
        if http_logger.level == logging.NOTSET or http_logger.level < logging.WARNING:
            http_logger.setLevel(logging.WARNING)


def sanitize_log_fields(fields: dict[str, Any]) -> dict[str, Any]:
    """Redact sensitive PII, credentials, GPS coordinates, and object keys from log dicts."""
    result = _redact(fields)
    return result if isinstance(result, dict) else {}


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            k: ("[REDACTED]" if str(k).lower() in _SENSITIVE_KEYS else _redact(v))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_redact(item) for item in value]
    if isinstance(value, str):
        return redact_presigned_urls(value)
    return value


class JsonLogFormatter(logging.Formatter):
    """Formats log records as single-line UTC JSON objects."""

    def __init__(self, service_name: str = "geobal-api") -> None:
        super().__init__()
        self.service_name = service_name

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "level": record.levelname,
            "service": self.service_name,
            "logger": record.name,
            "message": redact_presigned_urls(record.getMessage()),
            "request_id": request_id_ctx.get(),
        }
        extra_fields = getattr(record, "extra_fields", None)
        if isinstance(extra_fields, dict):
            payload.update(_redact(extra_fields))
        if record.exc_info:
            payload["exception"] = redact_presigned_urls(self.formatException(record.exc_info))
        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_logging(level: str = "INFO", service_name: str = "geobal-api") -> None:
    """Configure root handler with structured JSON output."""
    root = logging.getLogger()
    root.setLevel(level)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLogFormatter(service_name=service_name))
    root.handlers = [handler]
    for name, logger_obj in list(logging.root.manager.loggerDict.items()):
        if isinstance(logger_obj, logging.Logger) and (
            name == "geobal" or name.startswith("geobal.")
        ):
            logger_obj.disabled = False
    ensure_safe_http_client_logging()
