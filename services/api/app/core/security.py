"""Security primitives: Argon2id, JWT, opaque tokens, encrypted TOTP MFA, and rate limiting."""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import re
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any, NoReturn
from uuid import UUID, uuid4

import jwt
import pyotp
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, status

from app.adapters.cache import AdmissionUnavailableError, CacheBackend
from app.core.config import Settings
from app.core.observability import MetricsRegistry

_security_logger = logging.getLogger("geobal.security")

_HASHER = PasswordHasher(type=Type.ID)
_DUMMY_HASH = _HASHER.hash("geobal-dummy-password-for-timing-parity-123")
_LETTER_RE = re.compile(r"[A-Za-z]")
_DIGIT_RE = re.compile(r"\d")


def validate_password_strength(password: str) -> str:
    """Enforce baseline password policy: >= 10 chars with letter and digit."""
    if len(password) < 10:
        raise ValueError("Password must be at least 10 characters long.")
    if not _LETTER_RE.search(password) or not _DIGIT_RE.search(password):
        raise ValueError("Password must include at least one letter and one digit.")
    return password


def hash_password(plain_password: str) -> str:
    return _HASHER.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _HASHER.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False


def dummy_verify_password(plain_password: str) -> None:
    """Consume equivalent Argon2id verification time when an account does not exist."""
    verify_password(plain_password, _DUMMY_HASH)


def generate_opaque_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def hash_ip(ip_address: str | None, secret_key: str) -> str | None:
    if not ip_address:
        return None
    return hmac.new(
        secret_key.encode("utf-8"),
        ip_address.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _fernet_for_secret(secret_key: str) -> Fernet:
    digest = hashlib.sha256(f"{secret_key}:geobal-mfa-v1".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_mfa_secret(totp_secret: str, secret_key: str) -> str:
    return _fernet_for_secret(secret_key).encrypt(totp_secret.encode("utf-8")).decode("utf-8")


def decrypt_mfa_secret(ciphertext: str, secret_key: str) -> str:
    try:
        return _fernet_for_secret(secret_key).decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt stored MFA secret.") from exc


def generate_totp_secret() -> str:
    return pyotp.random_base32()


def build_totp_uri(email: str, totp_secret: str) -> str:
    return pyotp.TOTP(totp_secret).provisioning_uri(name=email, issuer_name="GEOBAL INTELLIGENCE")


def verify_totp_code(totp_secret: str, code: str) -> bool:
    normalized = code.strip().replace(" ", "")
    if len(normalized) != 6 or not normalized.isdigit():
        return False
    return pyotp.TOTP(totp_secret).verify(normalized, valid_window=1)


def create_access_token(
    user_id: UUID,
    settings: Settings,
    *,
    mfa_verified: bool = False,
    session_id: UUID | None = None,
) -> tuple[str, int]:
    """Mint a short-lived signed JWT access token returning (token, expires_in_seconds)."""
    now = datetime.now(UTC)
    expires_in = settings.access_token_ttl_minutes * 60
    exp = now + timedelta(seconds=expires_in)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": str(uuid4()),
        "mfa": mfa_verified,
    }
    if session_id is not None:
        payload["sid"] = str(session_id)
    token = jwt.encode(payload, settings.secret_key, algorithm="HS256")
    return token, expires_in


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    try:
        decoded = jwt.decode(
            token,
            settings.secret_key,
            algorithms=["HS256"],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={"require": ["sub", "iss", "aud", "iat", "exp", "jti"]},
        )
        return dict(decoded)
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
        ) from exc


class CodedHTTPException(HTTPException):
    """HTTPException carrying an explicit stable public error code."""

    def __init__(
        self,
        status_code: int,
        detail: str,
        *,
        error_code: str,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(status_code=status_code, detail=detail, headers=headers)
        self.error_code = error_code


def _safe_record_inference_metric(
    metrics: MetricsRegistry | None, outcome: str, reason: str
) -> None:
    if metrics is None:
        return
    try:
        metrics.record_inference_admission(outcome, reason)
    except Exception:  # noqa: BLE001
        # Observability errors must never alter admission decisions.
        _security_logger.debug("inference_admission_metric_failed")


def _raise_admission_unavailable(
    metrics: MetricsRegistry | None, reason: str
) -> NoReturn:
    _safe_record_inference_metric(metrics, "ADMISSION_UNAVAILABLE", reason)
    _security_logger.warning(
        "inference_admission_unavailable",
        extra={"extra_fields": {"outcome": "ADMISSION_UNAVAILABLE", "reason": reason}},
    )
    raise CodedHTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Inference admission is temporarily unavailable.",
        error_code="ADMISSION_UNAVAILABLE",
        headers={"Cache-Control": "no-store"},
    )


def enforce_rate_limit(
    cache: CacheBackend,
    bucket_key: str,
    max_attempts: int,
    window_seconds: int,
) -> None:
    """Atomic fixed-window counter rate limiter backed by CacheBackend (Redis Lua or locked)."""
    key = f"rl:{bucket_key}"
    count = cache.incr_with_ttl(key, window_seconds)
    if count > max_attempts:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait before trying again.",
            headers={"Retry-After": str(window_seconds)},
        )


def enforce_inference_rate_limits(
    cache: CacheBackend,
    settings: Settings,
    *,
    user_id: UUID,
    organization_id: UUID,
    metrics: MetricsRegistry | None = None,
) -> None:
    """Atomically enforce user-wide and tenant-wide inference quotas (OD-RP-01/05, P24-F04).

    User quota is scoped strictly to the authenticated user_id across all organizations so
    multi-organization membership cannot multiply personal inference quota; tenant quota is
    scoped to the trusted organization_id. No global third quota dimension is used.
    Standalone Redis 7 evaluates both keys atomically in one Lua script without requiring
    Redis Cluster hash tags (migrated from legacy ``rl:v1:infer:{<org>}:user:<user>`` /
    ``rl:v1:infer:{<org>}:tenant``).

    Must be called strictly AFTER authentication, RBAC, and tenant/ownership checks, and strictly
    BEFORE image storage retrieval, decoding, or inference execution.
    """
    if not isinstance(user_id, UUID) or not isinstance(organization_id, UUID):
        _raise_admission_unavailable(metrics, "invalid_quota_keys")

    if not settings.inference_quotas_configured:
        _raise_admission_unavailable(metrics, "config_missing")

    user_limit = settings.inference_rate_limit_user_max
    user_window = settings.inference_rate_limit_user_window_seconds
    tenant_limit = settings.inference_rate_limit_tenant_max
    tenant_window = settings.inference_rate_limit_tenant_window_seconds
    if (
        user_limit is None
        or user_window is None
        or tenant_limit is None
        or tenant_window is None
    ):
        _raise_admission_unavailable(metrics, "config_missing")

    if cache is None:
        _raise_admission_unavailable(metrics, "unsupported_adapter")

    is_redis = bool(getattr(cache, "is_distributed_redis", False))
    if settings.geobal_env in {"demo", "staging", "production"} and not is_redis:
        _raise_admission_unavailable(metrics, "unsupported_adapter")
    if (
        settings.geobal_env == "development"
        and settings.effective_inference_admission_backend == "redis"
        and not is_redis
    ):
        _raise_admission_unavailable(metrics, "fallback_prohibited")

    # User-wide quota prevents multi-org quota multiplication; tenant-wide quota bounds org usage.
    # Standalone Redis 7 evaluates both keys atomically in one Lua script without cluster hash tags.
    user_key = f"rl:v1:infer:user:{user_id}"
    tenant_key = f"rl:v1:infer:tenant:{organization_id}"

    try:
        result = cache.admit_inference_quota(
            user_key=user_key,
            tenant_key=tenant_key,
            user_limit=user_limit,
            user_window_seconds=user_window,
            tenant_limit=tenant_limit,
            tenant_window_seconds=tenant_window,
        )
    except AdmissionUnavailableError as exc:
        _raise_admission_unavailable(metrics, exc.reason)

    if not result.allowed:
        if result.retry_after_seconds is None or result.retry_after_seconds < 1:
            _raise_admission_unavailable(metrics, "invalid_ttl")
        _safe_record_inference_metric(metrics, "QUOTA_EXCEEDED", result.reason)
        _security_logger.info(
            "inference_quota_exceeded",
            extra={
                "extra_fields": {
                    "outcome": "QUOTA_EXCEEDED",
                    "reason": result.reason,
                }
            },
        )
        raise CodedHTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Inference rate limit exceeded. Please wait before trying again.",
            error_code="RATE_LIMITED",
            headers={
                "Retry-After": str(result.retry_after_seconds),
                "Cache-Control": "no-store",
            },
        )

    _safe_record_inference_metric(metrics, "ADMITTED", "ADMITTED")
