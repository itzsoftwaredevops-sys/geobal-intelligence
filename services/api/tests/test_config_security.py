"""Security invariant tests for runtime configuration."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from app.core.config import Settings
from ml.inference.engine import HttpInferenceClient
from ml.inference.engine import (
    validate_cropvision_service_token as ml_validate_token,
)
from ml.inference.engine import (
    validate_cropvision_service_url as ml_validate_url,
)
from pydantic import SecretStr, ValidationError

REPO_ROOT = Path(__file__).resolve().parents[3]
API_DIR = REPO_ROOT / "services" / "api"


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


_SYNTH_PROD_QUOTAS: dict[str, object] = {
    "redis_url": "redis://localhost:6379/0",
    "inference_rate_limit_user_max": 10,
    "inference_rate_limit_user_window_seconds": 60,
    "inference_rate_limit_tenant_max": 50,
    "inference_rate_limit_tenant_window_seconds": 60,
}


def test_production_accepts_strong_secret_and_s3_creds() -> None:
    cfg = Settings(
        geobal_env="production",
        secret_key="x" * 48,  # noqa: S106
        storage_backend="s3",
        s3_endpoint_url="https://s3.example.test",
        s3_access_key_id="AKIA_TEST",
        s3_secret_access_key="SECRET_TEST",  # noqa: S106
        **_SYNTH_PROD_QUOTAS,  # type: ignore[arg-type]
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
        **_SYNTH_PROD_QUOTAS,  # type: ignore[arg-type]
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
        **_SYNTH_PROD_QUOTAS,  # type: ignore[arg-type]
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
    normalized = ml_validate_url("https://cv.example.test/prefix/")
    assert normalized == "https://cv.example.test/prefix"
    client = HttpInferenceClient(normalized, service_token=canary)
    assert canary not in repr(client)
    assert f"{client.base_url}/v1/infer" == "https://cv.example.test/prefix/v1/infer"


# ---------------------------------------------------------------------------
# Phase 24A.2.2.2: Standalone API Config Import, ML Guard & Validator Parity
# ---------------------------------------------------------------------------


def _sanitized_subprocess_env() -> dict[str, str]:
    env: dict[str, str] = {
        "GEOBAL_ENV": "development",
        "REDIS_URL": "memory://ci",
        "STORAGE_BACKEND": "local",
        "DATABASE_URL": "sqlite:///:memory:",
    }
    for key in ("SYSTEMROOT", "WINDIR", "PATHEXT", "TEMP", "TMP", "PATH", "HOME"):
        if key in os.environ:
            env[key] = os.environ[key]
    return env


def test_api_config_imports_without_monorepo_root() -> None:
    """Standalone import from services/api without repo root in sys.path or PYTHONPATH."""
    script = (
        "import os, sys\n"
        "from pathlib import Path\n"
        f"repo = Path({str(REPO_ROOT.resolve())!r}).resolve()\n"
        "resolved = [str(Path(p or os.getcwd()).resolve()).lower() for p in sys.path]\n"
        "assert str(repo).lower() not in resolved, f'repo root leaked into sys.path: {resolved}'\n"
        "import app.core.config as cfg_mod\n"
        "from pydantic import SecretStr, ValidationError\n"
        "s_disabled = cfg_mod.Settings(geobal_env='development', storage_backend='local', "
        "cropvision_service_url='')\n"
        "assert s_disabled.cropvision_service_url == ''\n"
        "synth = 'cv-synth-standalone-' + ('q' * 24)\n"
        "s_https = cfg_mod.Settings(geobal_env='production', secret_key='p' * 48, "
        "storage_backend='local', cropvision_service_url='https://cv.example.test/api/', "
        "cropvision_service_token=SecretStr(synth), redis_url='redis://localhost:6379/0', "
        "inference_rate_limit_user_max=10, inference_rate_limit_user_window_seconds=60, "
        "inference_rate_limit_tenant_max=50, inference_rate_limit_tenant_window_seconds=60)\n"
        "assert synth not in repr(s_https) and synth not in str(s_https)\n"
        "s_loop = cfg_mod.Settings(geobal_env='development', storage_backend='local', "
        "cropvision_service_url='http://127.0.0.1:8010', "
        "cropvision_service_token=SecretStr(synth))\n"
        "assert s_loop.geobal_env == 'development'\n"
        "try:\n"
        "    cfg_mod.Settings(geobal_env='development', storage_backend='local', "
        "cropvision_service_url='https://cv.example.test', "
        "cropvision_service_token=SecretStr('bad-' + synth[:6]))\n"
        "except ValidationError as exc:\n"
        "    assert synth[:6] not in str(exc) and synth[:6] not in repr(exc)\n"
        "else:\n"
        "    raise AssertionError('invalid token must fail closed')\n"
        "try:\n"
        "    cfg_mod.Settings(geobal_env='production', secret_key='p' * 48, "
        "storage_backend='local', cropvision_service_url='http://127.0.0.1:8010', "
        "cropvision_service_token=SecretStr(synth))\n"
        "except ValidationError:\n"
        "    pass\n"
        "else:\n"
        "    raise AssertionError('production plaintext http must fail closed')\n"
        "from alembic.config import Config as AlembicConfig\n"
        "from alembic.script import ScriptDirectory\n"
        "al_cfg = AlembicConfig('alembic.ini')\n"
        "heads = ScriptDirectory.from_config(al_cfg).get_heads()\n"
        "assert len(heads) >= 1, 'expected at least one alembic head'\n"
        "print('API_CONFIG_STANDALONE_IMPORT_OK heads=' + ','.join(heads))\n"
    )
    proc = subprocess.run(  # noqa: S603
        [sys.executable, "-c", script],
        cwd=str(API_DIR),
        env=_sanitized_subprocess_env(),
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
    assert proc.returncode == 0, (
        f"Standalone import failed (rc={proc.returncode}):\n"
        f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    assert "API_CONFIG_STANDALONE_IMPORT_OK" in proc.stdout


def test_api_config_initialization_does_not_import_ml() -> None:
    """Explicit sys.meta_path import guard rejects any attempted import of ml or ml.*."""
    script = (
        "import sys\n"
        "from importlib.abc import MetaPathFinder\n"
        "preloaded = [m for m in sys.modules if m == 'ml' or m.startswith('ml.')]\n"
        "assert not preloaded, f'ml preloaded: {preloaded}'\n"
        "attempts = []\n"
        "class _BlockMl(MetaPathFinder):\n"
        "    def find_spec(self, fullname, path, target=None):\n"
        "        if fullname == 'ml' or fullname.startswith('ml.'):\n"
        "            attempts.append(fullname)\n"
        "            raise ImportError(f'ML_IMPORT_ATTEMPT:{fullname}')\n"
        "        return None\n"
        "sys.meta_path.insert(0, _BlockMl())\n"
        "import app.core.config as cfg_mod\n"
        "from pydantic import SecretStr, ValidationError\n"
        "synth = 'cv-synth-noml-' + ('n' * 24)\n"
        "cfg_mod.Settings(geobal_env='development', storage_backend='local', "
        "cropvision_service_url='http://localhost:8010', "
        "cropvision_service_token=SecretStr(synth))\n"
        "try:\n"
        "    cfg_mod.Settings(geobal_env='development', storage_backend='local', "
        "cropvision_service_url='ftp://bad.example.test', "
        "cropvision_service_token=SecretStr(synth))\n"
        "except ValidationError:\n"
        "    pass\n"
        "assert attempts == [], f'unexpected ml import attempts: {attempts}'\n"
        "print('API_CONFIG_NO_ML_IMPORT_OK attempts=0')\n"
    )
    proc = subprocess.run(  # noqa: S603
        [sys.executable, "-c", script],
        cwd=str(API_DIR),
        env=_sanitized_subprocess_env(),
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
    assert proc.returncode == 0, (
        f"ML import guard tripped (rc={proc.returncode}):\n"
        f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    assert "API_CONFIG_NO_ML_IMPORT_OK attempts=0" in proc.stdout


@pytest.mark.parametrize(
    ("raw_url", "allow_loopback", "expected_valid", "expected_normalized"),
    [
        ("https://cv.example.test", False, True, "https://cv.example.test"),
        ("https://cv.example.test/", True, True, "https://cv.example.test"),
        ("https://cv.example.test:8443/prefix/", False, True, "https://cv.example.test:8443/prefix"),
        ("http://localhost:8010", True, True, "http://localhost:8010"),
        ("http://127.0.0.1:8010/", True, True, "http://127.0.0.1:8010"),
        ("http://[::1]:8010", True, True, "http://[::1]:8010"),
        ("http://localhost:8010", False, False, None),
        ("http://127.0.0.1:8010", False, False, None),
        ("http://[::1]:8010", False, False, None),
        ("http://cv.internal.local:8010", True, False, None),
        ("http://localhost.evil.test:8010", True, False, None),
        ("http://127.0.0.2:8010", True, False, None),
        ("", True, False, None),
        ("ftp://cv.example.test", True, False, None),
        ("file:///etc/passwd", True, False, None),
        ("HTTPS://cv.example.test", True, False, None),
        ("https:///v1/infer", True, False, None),
        ("https://user:pass@cv.example.test", True, False, None),
        ("https://cv.example.test?debug=1", True, False, None),
        ("https://cv.example.test#frag", True, False, None),
        ("https://cv.example.test:abc", True, False, None),
        ("https://cv.example.test:0", True, False, None),
        ("https://cv.example.test:70000", True, False, None),
        ("https://cv.example.test ", True, False, None),
        (" https://cv.example.test", True, False, None),
        ("https://cv.example.test\n", True, False, None),
        ("https://cv.example.test\\evil", True, False, None),
        ("https://cv.example.test/%2e%2e", True, False, None),
        ("https://cv.example.test/a;b", True, False, None),
        ("https://cv.example.test/a/../b", True, False, None),
        ("https://cv.example.test//v1", True, False, None),
        ("https://cv.example.test/./v1", True, False, None),
        ("https://cv.example.test/.", True, False, None),
    ],
)
def test_cropvision_url_validator_parity(
    raw_url: str,
    allow_loopback: bool,
    expected_valid: bool,
    expected_normalized: str | None,
) -> None:
    """Enforce exact behavioral parity between API config and ML URL validators."""
    from app.core.config import validate_cropvision_service_url as api_validate_url

    if expected_valid:
        assert api_validate_url(raw_url, allow_loopback_http=allow_loopback) == expected_normalized
        assert ml_validate_url(raw_url, allow_loopback_http=allow_loopback) == expected_normalized
    else:
        with pytest.raises(ValueError, match="CROPVISION_SERVICE_URL"):
            api_validate_url(raw_url, allow_loopback_http=allow_loopback)
        with pytest.raises(ValueError, match="CROPVISION_SERVICE_URL"):
            ml_validate_url(raw_url, allow_loopback_http=allow_loopback)


@pytest.mark.parametrize(
    ("candidate", "expected_valid"),
    [
        ("a" * 24, True),
        ("b" * 36, True),
        ("c" * 512, True),
        ("", False),
        ("d" * 23, False),
        ("e" * 513, False),
        (" " + ("f" * 24), False),
        (("g" * 24) + " ", False),
        (("h" * 12) + " " + ("h" * 12), False),
        (("i" * 12) + "\n" + ("i" * 12), False),
        (("j" * 12) + "\t" + ("j" * 12), False),
        (("k" * 12) + "\x00" + ("k" * 12), False),
        (("l" * 12) + "," + ("l" * 12), False),
        (("m" * 23) + "\u00e9", False),
    ],
)
def test_cropvision_token_validator_parity_and_secret_safety(
    candidate: str, expected_valid: bool
) -> None:
    """Enforce exact behavioral parity and secret-safe errors between token validators."""
    from app.core.config import validate_cropvision_service_token as api_validate_token

    if expected_valid:
        expected_bytes = candidate.encode("ascii")
        assert api_validate_token(candidate) == expected_bytes
        assert ml_validate_token(candidate) == expected_bytes
    else:
        with pytest.raises(ValueError, match="CROPVISION_SERVICE_TOKEN") as api_exc:
            api_validate_token(candidate)
        with pytest.raises(ValueError, match="CROPVISION_SERVICE_TOKEN") as ml_exc:
            ml_validate_token(candidate)
        if candidate.strip():
            assert candidate not in str(api_exc.value)
            assert candidate not in repr(api_exc.value)
            assert candidate not in str(ml_exc.value)
            assert candidate not in repr(ml_exc.value)


@pytest.mark.parametrize(
    ("url", "token_kind", "env_name", "expected_ok"),
    [
        ("", "absent", "production", True),
        ("https://cv.example.test", "valid", "production", True),
        ("https://cv.example.test", "absent", "production", False),
        ("https://cv.example.test", "invalid", "production", False),
        ("http://127.0.0.1:8010", "valid", "development", True),
        ("http://127.0.0.1:8010", "valid", "demo", False),
        ("http://127.0.0.1:8010", "valid", "staging", False),
        ("http://127.0.0.1:8010", "valid", "production", False),
        ("ftp://cv.example.test", "valid", "development", False),
        ("ftp://cv.example.test", "invalid", "development", False),
        ("https://cv.example.test", "valid", "unknown-env", False),
    ],
)
def test_cropvision_config_pair_and_env_matrix(
    url: str, token_kind: str, env_name: str, expected_ok: bool
) -> None:
    """Verify combined (URL, credential, environment) fail-closed decisions."""
    token_map = {
        "absent": "",
        "invalid": "short-bad",
        "valid": _synth_cv_cred("pair"),
    }
    kwargs: dict[str, object] = {
        "geobal_env": env_name,
        "storage_backend": "local",
        "cropvision_service_url": url,
        "cropvision_service_token": SecretStr(token_map[token_kind]),
    }
    if env_name in {"demo", "staging", "production"}:
        kwargs.update(_SYNTH_PROD_QUOTAS)
    if env_name in {"staging", "production"}:
        kwargs["secret_key"] = "p" * 48
    if expected_ok:
        cfg = Settings(**kwargs)  # type: ignore[arg-type]
        assert cfg.cropvision_service_url == url
    else:
        with pytest.raises(ValidationError):
            Settings(**kwargs)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Phase 24: Inference Quota Configuration Contract (G01–G12 / OD-RP-02 / OD-RP-02.1)
# ---------------------------------------------------------------------------


def test_inference_quota_config_g01_to_g11() -> None:
    # G01: Valid explicit development configuration
    dev_mem = Settings(
        geobal_env="development",
        storage_backend="local",
        redis_url="memory://dev",
        inference_admission_backend="memory",
        inference_rate_limit_user_max=5,
        inference_rate_limit_user_window_seconds=60,
        inference_rate_limit_tenant_max=10,
        inference_rate_limit_tenant_window_seconds=60,
    )
    assert dev_mem.inference_quotas_configured is True
    assert dev_mem.effective_inference_admission_backend == "memory"

    # G02: Unconfigured development initializes cleanly without unvalidated defaults
    dev_unconf = Settings(
        geobal_env="development",
        storage_backend="local",
        redis_url="memory://dev",
    )
    assert dev_unconf.inference_quotas_configured is False
    assert dev_unconf.inference_rate_limit_user_max is None
    assert dev_unconf.inference_rate_limit_tenant_max is None

    # G05: Development Redis admission accepted
    dev_redis = Settings(
        geobal_env="development",
        storage_backend="local",
        redis_url="redis://localhost:6379/0",
        inference_admission_backend="redis",
        inference_rate_limit_user_max=5,
        inference_rate_limit_user_window_seconds=60,
        inference_rate_limit_tenant_max=10,
        inference_rate_limit_tenant_window_seconds=60,
    )
    assert dev_redis.effective_inference_admission_backend == "redis"

    # G06, G07, G08: demo, staging, production require explicit quota configuration
    for env_name in ("demo", "staging", "production"):
        kw: dict[str, object] = {
            "geobal_env": env_name,
            "storage_backend": "local",
            "redis_url": "redis://localhost:6379/0",
        }
        if env_name in {"staging", "production"}:
            kw["secret_key"] = "p" * 48
        with pytest.raises(ValidationError, match="INFERENCE_RATE_LIMIT"):
            Settings(**kw)  # type: ignore[arg-type]

    # G11: memory adapter and non-Redis URLs rejected outside development
    for env_name in ("demo", "staging", "production"):
        kw_mem: dict[str, object] = {
            "geobal_env": env_name,
            "storage_backend": "local",
            "inference_admission_backend": "memory",
            **_SYNTH_PROD_QUOTAS,
        }
        if env_name in {"staging", "production"}:
            kw_mem["secret_key"] = "p" * 48
        with pytest.raises(ValidationError, match="prohibited outside development"):
            Settings(**kw_mem)  # type: ignore[arg-type]

        kw_url: dict[str, object] = {
            "geobal_env": env_name,
            "storage_backend": "local",
            **_SYNTH_PROD_QUOTAS,
            "redis_url": "memory://forbidden",
        }
        if env_name in {"staging", "production"}:
            kw_url["secret_key"] = "p" * 48
        with pytest.raises(ValidationError, match="REDIS_URL"):
            Settings(**kw_url)  # type: ignore[arg-type]

    # G09: partial configuration rejected
    with pytest.raises(ValidationError, match="partial"):
        Settings(
            geobal_env="development",
            storage_backend="local",
            inference_rate_limit_user_max=5,
            inference_rate_limit_user_window_seconds=60,
        )

    # Cross-field consistency: user_max > tenant_max when user_window >= tenant_window
    with pytest.raises(ValidationError, match="cannot exceed"):
        Settings(
            geobal_env="development",
            storage_backend="local",
            inference_rate_limit_user_max=20,
            inference_rate_limit_user_window_seconds=60,
            inference_rate_limit_tenant_max=10,
            inference_rate_limit_tenant_window_seconds=60,
        )


@pytest.mark.parametrize(
    "bad_val",
    [0, -1, True, False, 1.5, "10.5", "-5", "true", "1e2", 1_000_001],
)
def test_inference_quota_config_g10_rejects_invalid_numbers(bad_val: object) -> None:
    with pytest.raises(ValidationError):
        Settings(
            geobal_env="development",
            storage_backend="local",
            inference_rate_limit_user_max=bad_val,  # type: ignore[arg-type]
            inference_rate_limit_user_window_seconds=60,
            inference_rate_limit_tenant_max=10,
            inference_rate_limit_tenant_window_seconds=60,
        )


def test_inference_quota_config_empty_string_treated_as_unset() -> None:
    cfg = Settings(
        geobal_env="development",
        storage_backend="local",
        inference_rate_limit_user_max="",  # type: ignore[arg-type]
        inference_rate_limit_user_window_seconds="",  # type: ignore[arg-type]
        inference_rate_limit_tenant_max="",  # type: ignore[arg-type]
        inference_rate_limit_tenant_window_seconds="",  # type: ignore[arg-type]
    )
    assert cfg.inference_quotas_configured is False


def test_inference_quota_config_g12_standalone_and_alembic() -> None:
    """G12 & RP-G09: standalone config import rejects partial/prod-missing quotas, no ml import."""
    script = (
        "import sys\n"
        "from importlib.abc import MetaPathFinder\n"
        "attempts = []\n"
        "class _BlockMl(MetaPathFinder):\n"
        "    def find_spec(self, fullname, path, target=None):\n"
        "        if fullname == 'ml' or fullname.startswith('ml.'):\n"
        "            attempts.append(fullname)\n"
        "            raise ImportError(fullname)\n"
        "        return None\n"
        "sys.meta_path.insert(0, _BlockMl())\n"
        "import app.core.config as cfg_mod\n"
        "from pydantic import ValidationError\n"
        "assert cfg_mod.Settings(geobal_env='development').inference_quotas_configured is False\n"
        "try:\n"
        "    cfg_mod.Settings(geobal_env='production', secret_key='x'*48, "
        "redis_url='redis://localhost:6379/0')\n"
        "except ValidationError:\n"
        "    pass\n"
        "else:\n"
        "    raise AssertionError('production missing quotas must fail closed')\n"
        "from alembic.config import Config as AlembicConfig\n"
        "from alembic.script import ScriptDirectory\n"
        "sd = ScriptDirectory.from_config(AlembicConfig('alembic.ini'))\n"
        "print('QUOTA_STANDALONE_OK heads=' + ','.join(sd.get_heads()) + "
        "' bases=' + ','.join(sd.get_bases()))\n"
        "assert attempts == []\n"
    )
    proc = subprocess.run(  # noqa: S603
        [sys.executable, "-c", script],
        cwd=str(API_DIR),
        env=_sanitized_subprocess_env(),
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert "QUOTA_STANDALONE_OK" in proc.stdout
