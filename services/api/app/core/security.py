"""Security primitives: Argon2id, JWT, opaque tokens, encrypted TOTP MFA, and rate limiting."""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import jwt
import pyotp
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, status

from app.adapters.cache import CacheBackend
from app.core.config import Settings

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


def enforce_rate_limit(
    cache: CacheBackend,
    bucket_key: str,
    max_attempts: int,
    window_seconds: int,
) -> None:
    """Fixed-window counter rate limiter backed by CacheBackend (Redis or in-memory)."""
    key = f"rl:{bucket_key}"
    raw = cache.get(key)
    count = int(raw) if raw is not None and raw.isdigit() else 0
    if count >= max_attempts:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait before trying again.",
            headers={"Retry-After": str(window_seconds)},
        )
    cache.set(key, str(count + 1), ttl_seconds=window_seconds)
