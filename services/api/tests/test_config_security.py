"""Security invariant tests for runtime configuration."""

from __future__ import annotations

import pytest
from app.core.config import Settings
from pydantic import ValidationError


def test_production_rejects_default_or_short_secret() -> None:
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(
            geobal_env="production",
            storage_backend="local",
        )
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(
            geobal_env="staging",
            secret_key="too-short",  # noqa: S106
            storage_backend="local",
        )


def test_cors_rejects_wildcard() -> None:
    with pytest.raises(ValidationError, match="wildcard"):
        Settings(geobal_env="development", cors_origins="*")


def test_production_accepts_strong_secret_and_s3_creds() -> None:
    cfg = Settings(
        geobal_env="production",
        secret_key="x" * 48,  # noqa: S106
        storage_backend="s3",
        s3_endpoint_url="https://s3.example.test",
        s3_access_key_id="AKIA_TEST",
        s3_secret_access_key="SECRET_TEST",  # noqa: S106
    )
    assert cfg.is_production_like is True
