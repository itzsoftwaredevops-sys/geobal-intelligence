"""Regression tests for Phase 20 object storage security, backup scripts, and log redaction."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from app.adapters.storage import (
    S3ObjectStorageAdapter,
    validate_bucket_name,
    validate_object_key,
)
from app.core.config import Settings
from app.core.logging import JsonLogFormatter, sanitize_log_fields
from app.core.observability import MetricsRegistry


def test_storage_key_and_bucket_validation() -> None:
    for bad in [
        "../secret.env",
        "orgs//double/slash.png",
        "/leading.png",
        "back\\slash.png",
        "null\x00byte.png",
        "ctrl\nchar.png",
        "a" * 513,
        "",
    ]:
        with pytest.raises(ValueError):
            validate_object_key(bad)

    assert validate_object_key("orgs/a-1/obs/b_2/leaf.webp") == "orgs/a-1/obs/b_2/leaf.webp"
    for bad_bucket in ["", "UPPER", "ab", "a..b", "bad_bucket"]:
        with pytest.raises(ValueError):
            validate_bucket_name(bad_bucket)
    assert validate_bucket_name("geobal-private-media") == "geobal-private-media"


def test_sigv4_deterministic_path_and_virtual_addressing() -> None:
    fixed_ts = datetime(2026, 12, 23, 12, 0, 0, tzinfo=UTC)

    path_s3 = S3ObjectStorageAdapter(
        endpoint_url="https://s3.example.test",
        region="us-east-1",
        bucket="geobal-media",
        access_key_id="AKIAEXAMPLE",
        secret_access_key="SECRETEXAMPLEKEY",  # noqa: S106
        addressing_style="path",
    )
    path_url_1 = path_s3.presign_url("orgs/demo/img-1.jpg", expires_in=300, now=fixed_ts)
    path_url_2 = path_s3.presign_url("orgs/demo/img-1.jpg", expires_in=300, now=fixed_ts)
    assert path_url_1 == path_url_2
    assert path_url_1.startswith("https://s3.example.test/geobal-media/orgs/demo/img-1.jpg?")
    assert "X-Amz-Algorithm=AWS4-HMAC-SHA256" in path_url_1
    assert "X-Amz-Date=20261223T120000Z" in path_url_1
    assert "X-Amz-Expires=300" in path_url_1

    virt_s3 = S3ObjectStorageAdapter(
        endpoint_url="https://s3.amazonaws.com",
        region="af-south-1",
        bucket="geobal-media",
        access_key_id="AKIAEXAMPLE",
        secret_access_key="SECRETEXAMPLEKEY",  # noqa: S106
        addressing_style="virtual",
    )
    virt_url = virt_s3.presign_url("orgs/demo/img-1.jpg", expires_in=600, now=fixed_ts)
    assert virt_url.startswith("https://geobal-media.s3.amazonaws.com/orgs/demo/img-1.jpg?")
    assert "af-south-1" in virt_url

    # Bad TTL and unsupported methods rejected
    with pytest.raises(ValueError):
        path_s3.presign_url("orgs/demo/img-1.jpg", expires_in=0)
    with pytest.raises(ValueError):
        path_s3.presign_url("orgs/demo/img-1.jpg", expires_in=3601)
    with pytest.raises(ValueError):
        path_s3.presign_url("orgs/demo/img-1.jpg", method="TRACE")


def test_s3_health_check_redacts_presigned_url_on_error() -> None:
    s3 = S3ObjectStorageAdapter(
        endpoint_url="https://s3.example.test",
        region="us-east-1",
        bucket="geobal-media",
        access_key_id="AKIA_SUPER_SECRET_ID",
        secret_access_key="SUPER_SECRET_KEY",  # noqa: S106
    )
    with patch.object(
        httpx.Client,
        "head",
        side_effect=httpx.ConnectError(
            "failed connecting to https://s3.example.test?X-Amz-Signature=deadbeef"
        ),
    ):
        health = s3.health_check()
    assert health.status == "unavailable"
    assert "X-Amz-Signature" not in (health.detail or "")
    assert "AKIA_SUPER_SECRET_ID" not in (health.detail or "")
    assert "ConnectError" in (health.detail or "")


def test_s3_staging_requires_https_and_tls_verify() -> None:
    with pytest.raises(ValueError, match="https://"):
        Settings(
            geobal_env="staging",
            secret_key="a" * 40,
            storage_backend="s3",
            s3_endpoint_url="http://minio:9000",
            s3_access_key_id="ak",
            s3_secret_access_key="sk",  # noqa: S106
        )
    with pytest.raises(ValueError, match="S3_VERIFY_TLS"):
        Settings(
            geobal_env="production",
            secret_key="a" * 40,
            storage_backend="s3",
            s3_endpoint_url="https://s3.example.test",
            s3_verify_tls=False,
            s3_access_key_id="ak",
            s3_secret_access_key="sk",  # noqa: S106
        )


def test_log_sanitization_and_backup_metrics() -> None:
    cleaned = sanitize_log_fields(
        {
            "job_id": "abc",
            "password": "pw",
            "presigned_url": "https://secret",
            "object_key": "orgs/x/y.png",
            "latitude": 12.0,
            "longitude": 8.5,
            "email": "a@b.com",
            "nested": {"refresh_token": "tok", "ok": 1},
        }
    )
    assert cleaned["job_id"] == "abc"
    assert cleaned["password"] == "[REDACTED]"  # noqa: S105
    assert cleaned["presigned_url"] == "[REDACTED]"
    assert cleaned["object_key"] == "[REDACTED]"
    assert cleaned["latitude"] == "[REDACTED]"
    assert cleaned["longitude"] == "[REDACTED]"
    assert cleaned["email"] == "[REDACTED]"
    assert cleaned["nested"]["refresh_token"] == "[REDACTED]"  # noqa: S105
    assert cleaned["nested"]["ok"] == 1

    formatter = JsonLogFormatter("geobal-api")
    rec = logging.LogRecord("test", logging.INFO, __file__, 1, "msg", (), None)
    rec.extra_fields = {"token": "abc", "status": "ok"}
    out = formatter.format(rec)
    assert "abc" not in out
    assert "[REDACTED]" in out

    m = MetricsRegistry()
    m.record_backup_verification("verified")
    m.record_privacy_deletion("COMPLETED")
    prom = m.render_prometheus_text()
    assert 'geobal_backup_verifications_total{status="verified"} 1' in prom
    assert 'geobal_privacy_deletions_total{status="COMPLETED"} 1' in prom


def test_backup_and_restore_scripts_enforce_hardening_invariants() -> None:
    root = Path(__file__).resolve().parents[3]
    backup = (root / "infrastructure" / "database" / "backup.sh").read_text(encoding="utf-8")
    restore = (root / "infrastructure" / "database" / "restore.sh").read_text(encoding="utf-8")

    for required in (
        "umask 077",
        "mktemp -d",
        "trap cleanup EXIT",
        "pg_restore --list",
        "BACKUP_ENCRYPTION_KEY_FILE",
        "BACKUP_ENCRYPTION_PASSPHRASE",
        "unset PGPASSWORD",
        '"off_host_uploaded": false',
        '"restore_verified": false',
    ):
        assert required in backup

    for required in (
        "umask 077",
        "mktemp -d",
        "trap cleanup EXIT",
        "--confirm-restore",
        "sha256sum -c",
        "pg_restore --list",
        "unset PGPASSWORD",
    ):
        assert required in restore
