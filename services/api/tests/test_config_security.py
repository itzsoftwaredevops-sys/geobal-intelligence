"""Security invariant tests for runtime configuration."""

from __future__ import annotations

import pytest
from app.core.config import Settings
from ml.inference.engine import (
    HttpInferenceClient,
    validate_cropvision_service_url,
)
from pydantic import SecretStr, ValidationError


def _synth_cv_cred(label: str) -> str:
    """Build an explicitly synthetic opaque test credential (>= 24 printable ASCII chars)."""
    return f"cv-synth-{label}-" + ("k" * 24)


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


def test_cv_config_t01_t02_t13_t15_valid_https_dev_loopback_and_disabled() -> None:
    """CV-CONFIG-T01, T02, T13, T15."""
    cred = _synth_cv_cred("cfg01")

    # CV-CONFIG-T01: valid HTTPS service URL in production
    prod_cfg = Settings(
        geobal_env="production",
        secret_key="p" * 48,  # noqa: S106
        storage_backend="local",
        cropvision_service_url="https://cropvision.internal.example.test/api/",
        cropvision_service_token=SecretStr(cred),
    )
    assert prod_cfg.cropvision_service_url == "https://cropvision.internal.example.test/api/"

    # CV-CONFIG-T02 & T15: explicit development loopback HTTP URL permitted
    for loop_url in (
        "http://localhost:8010",
        "http://127.0.0.1:8010",
        "http://[::1]:8010",
    ):
        dev_cfg = Settings(
            geobal_env="development",
            storage_backend="local",
            cropvision_service_url=loop_url,
            cropvision_service_token=SecretStr(cred),
        )
        assert dev_cfg.geobal_env == "development"

    # CV-CONFIG-T13: remote backend disabled requires no CropVision credential
    disabled = Settings(
        geobal_env="production",
        secret_key="p" * 48,  # noqa: S106
        storage_backend="local",
        cropvision_service_url="",
        cropvision_service_token=SecretStr(""),
    )
    assert disabled.cropvision_service_url == ""


@pytest.mark.parametrize(
    ("case_id", "bad_url"),
    [
        ("CV-CONFIG-T03-ftp", "ftp://cropvision.example.test"),
        ("CV-CONFIG-T03-file", "file:///etc/passwd"),
        ("CV-CONFIG-T03-upper", "HTTPS://cropvision.example.test"),
        ("CV-CONFIG-T04-nohost", "https:///v1/infer"),
        ("CV-CONFIG-T05-userinfo", "https://user:pass@cropvision.example.test"),
        ("CV-CONFIG-T06-query", "https://cropvision.example.test?debug=1"),
        ("CV-CONFIG-T07-fragment", "https://cropvision.example.test#frag"),
        ("CV-CONFIG-T08-port-alpha", "https://cropvision.example.test:abc"),
        ("CV-CONFIG-T08-port-range", "https://cropvision.example.test:70000"),
        ("CV-CONFIG-T09-space", "https://cropvision.example.test "),
        ("CV-CONFIG-T09-ctrl", "https://cropvision.example.test\n"),
        ("CV-CONFIG-T10-backslash", "https://cropvision.example.test\\evil"),
        ("CV-CONFIG-T10-percent", "https://cropvision.example.test/%2e%2e"),
        ("CV-CONFIG-T10-traversal", "https://cropvision.example.test/a/../b"),
        ("CV-CONFIG-T10-double-slash", "https://cropvision.example.test//v1"),
    ],
)
def test_cv_config_t03_to_t10_rejects_unsafe_or_malformed_urls(
    case_id: str, bad_url: str
) -> None:
    """CV-CONFIG-T03..T10."""
    cred = _synth_cv_cred("badurl")
    with pytest.raises(ValidationError, match="CROPVISION_SERVICE_URL"):
        Settings(
            geobal_env="development",
            storage_backend="local",
            cropvision_service_url=bad_url,
            cropvision_service_token=SecretStr(cred),
        )
    assert case_id.startswith("CV-CONFIG-")


@pytest.mark.parametrize("env_name", ["demo", "staging", "production"])
def test_cv_config_t11_rejects_plaintext_http_outside_development(env_name: str) -> None:
    """CV-CONFIG-T11: non-development environments reject plaintext HTTP (even loopback)."""
    cred = _synth_cv_cred("nohttp")
    kwargs: dict[str, object] = {
        "geobal_env": env_name,
        "storage_backend": "local",
        "cropvision_service_url": "http://127.0.0.1:8010",
        "cropvision_service_token": SecretStr(cred),
    }
    if env_name in {"staging", "production"}:
        kwargs["secret_key"] = "s" * 48
    with pytest.raises(ValidationError, match="https://"):
        Settings(**kwargs)  # type: ignore[arg-type]

    # Non-loopback HTTP is rejected even in development
    with pytest.raises(ValidationError, match="https://"):
        Settings(
            geobal_env="development",
            storage_backend="local",
            cropvision_service_url="http://cropvision.internal.local:8010",
            cropvision_service_token=SecretStr(cred),
        )


def test_cv_config_t12_t14_missing_cred_and_ambiguous_env() -> None:
    """CV-CONFIG-T12 & T14."""
    with pytest.raises(ValidationError, match="CROPVISION_SERVICE_TOKEN"):
        Settings(
            geobal_env="development",
            storage_backend="local",
            cropvision_service_url="https://cropvision.example.test",
            cropvision_service_token=SecretStr(""),
        )

    # CV-CONFIG-T14: unknown/ambiguous environment classification rejected
    with pytest.raises(ValidationError):
        Settings(
            geobal_env="dev-bypass",  # type: ignore[arg-type]
            storage_backend="local",
        )


def test_cv_config_t16_t17_t18_secret_redaction_and_endpoint_preservation() -> None:
    """CV-CONFIG-T16, T17, T18 & CV-SECRET-T07."""
    canary = _synth_cv_cred("CANARY_CFG_991")

    cfg = Settings(
        geobal_env="development",
        storage_backend="local",
        cropvision_service_url="https://cv.example.test/prefix/",
        cropvision_service_token=SecretStr(canary),
    )
    assert canary not in repr(cfg)
    assert canary not in str(cfg)
    assert canary not in repr(cfg.model_dump())

    # CV-CONFIG-T17 / CV-SECRET-T07: invalid token error never discloses canary
    bad_canary = "bad-" + canary[:10]
    with pytest.raises(ValidationError) as exc_info:
        Settings(
            geobal_env="development",
            storage_backend="local",
            cropvision_service_url="https://cv.example.test",
            cropvision_service_token=SecretStr(bad_canary),
        )
    assert bad_canary not in str(exc_info.value)

    # CV-CONFIG-T18: validated URL preserves intended destination without mutation
    normalized = validate_cropvision_service_url("https://cv.example.test/prefix/")
    assert normalized == "https://cv.example.test/prefix"
    client = HttpInferenceClient(normalized, service_token=canary)
    assert canary not in repr(client)
    assert f"{client.base_url}/v1/infer" == "https://cv.example.test/prefix/v1/infer"
