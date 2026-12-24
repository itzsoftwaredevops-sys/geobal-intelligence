"""Phase 21.3 Workstream G: PostgreSQL 16 backup/restore compatibility & security tests."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from check_pg_compat import (  # noqa: E402
    parse_pg_tool_version,
    parse_server_version_num,
    sanitize_pg_uri,
    validate_pg_compatibility,
    verify_live_environment,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKUP_SH = REPO_ROOT / "infrastructure" / "database" / "backup.sh"
RESTORE_SH = REPO_ROOT / "infrastructure" / "database" / "restore.sh"
DRILL_SH = REPO_ROOT / "infrastructure" / "database" / "run_backup_restore_drill.sh"
CI_YML = REPO_ROOT / ".github" / "workflows" / "ci.yml"


def _find_bash() -> str | None:
    exe = shutil.which("bash")
    if exe:
        return exe
    git_bash = Path(r"C:\Program Files\Git\bin\bash.exe")
    return str(git_bash) if git_bash.exists() else None


def test_parse_pg_versions_and_accept_matching_pg16() -> None:
    assert parse_pg_tool_version("pg_dump (PostgreSQL) 16.4 (Debian 16.4-1.pgdg110+2)") == (
        16,
        "16.4",
    )
    assert parse_pg_tool_version("pg_restore (PostgreSQL) 17.2") == (17, "17.2")
    assert parse_server_version_num("160004") == 16

    with pytest.raises(ValueError, match="Unable to parse"):
        parse_pg_tool_version("not-a-version")
    with pytest.raises(ValueError, match="Invalid PostgreSQL server_version_num"):
        parse_server_version_num("abc")

    report = validate_pg_compatibility(
        pg_dump_version="pg_dump (PostgreSQL) 16.4 (Debian 16.4-1.pgdg110+2)",
        pg_restore_version="pg_restore (PostgreSQL) 16.4 (Debian 16.4-1.pgdg110+2)",
        psql_version="psql (PostgreSQL) 16.4 (Debian 16.4-1.pgdg110+2)",
        server_version_num="160004",
        expected_major=16,
    )
    assert report["compatible"] is True
    assert report["server_major"] == 16
    assert report["pg_dump_version"] == "16.4"
    assert report["pg_restore_version"] == "16.4"
    assert report["psql_version"] == "16.4"


def test_major_version_mismatch_and_incompatible_restore_client_rejected() -> None:
    # PG 17/18 client dumping against PG 16 server (reproduces transaction_timeout root cause)
    with pytest.raises(ValueError, match="pg_dump=17 != server=16"):
        validate_pg_compatibility(
            pg_dump_version="pg_dump (PostgreSQL) 17.2",
            pg_restore_version="pg_restore (PostgreSQL) 17.2",
            psql_version="psql (PostgreSQL) 17.2",
            server_version_num="160004",
            expected_major=16,
        )

    # Incompatible restore client even when pg_dump and psql match PG 16
    with pytest.raises(ValueError, match="pg_restore=17 != server=16"):
        validate_pg_compatibility(
            pg_dump_version="pg_dump (PostgreSQL) 16.4",
            pg_restore_version="pg_restore (PostgreSQL) 17.1",
            psql_version="psql (PostgreSQL) 16.4",
            server_version_num="160004",
            expected_major=16,
        )

    # Matching 17/17 rejected when expected_major=16
    with pytest.raises(ValueError, match="server=17 != expected=16"):
        validate_pg_compatibility(
            pg_dump_version="pg_dump (PostgreSQL) 17.2",
            pg_restore_version="pg_restore (PostgreSQL) 17.2",
            psql_version="psql (PostgreSQL) 17.2",
            server_version_num="170002",
            expected_major=16,
        )


def test_missing_pg_dump_and_pg_restore_fail_explicitly() -> None:
    with pytest.raises(ValueError, match="pg_dump"):
        validate_pg_compatibility(
            pg_dump_version=None,
            pg_restore_version="pg_restore (PostgreSQL) 16.4",
            psql_version="psql (PostgreSQL) 16.4",
            server_version_num="160004",
        )
    with pytest.raises(ValueError, match="pg_restore"):
        validate_pg_compatibility(
            pg_dump_version="pg_dump (PostgreSQL) 16.4",
            pg_restore_version=None,
            psql_version="psql (PostgreSQL) 16.4",
            server_version_num="160004",
        )

    with (
        patch(
            "check_pg_compat.shutil.which",
            side_effect=lambda t: None if t == "pg_dump" else f"/usr/bin/{t}",
        ),
        patch("check_pg_compat._run_tool", return_value="psql (PostgreSQL) 16.4"),
        pytest.raises(ValueError, match="pg_dump"),
    ):
        verify_live_environment("postgresql://user:secret_pw@localhost:5432/postgres", 16)

    with (
        patch(
            "check_pg_compat.shutil.which",
            side_effect=lambda t: None if t == "pg_restore" else f"/usr/bin/{t}",
        ),
        patch("check_pg_compat._run_tool", return_value="pg_dump (PostgreSQL) 16.4"),
        pytest.raises(ValueError, match="pg_restore"),
    ):
        verify_live_environment("postgresql://user:secret_pw@localhost:5432/postgres", 16)


def test_sanitize_pg_uri_and_live_report_redact_secrets() -> None:
    safe_uri, password = sanitize_pg_uri(
        "postgresql://geobal_ci:super_secret_pw@localhost:5432/postgres"
    )
    assert password == "super_secret_pw"  # noqa: S105
    assert safe_uri == "postgresql://geobal_ci@localhost:5432/postgres"
    assert "super_secret_pw" not in safe_uri

    def fake_run(cmd: list[str], env: dict[str, str] | None = None) -> str:
        if cmd[-1] == "--version":
            name = Path(cmd[0]).name
            return f"{name} (PostgreSQL) 16.4 (Debian 16.4-1.pgdg110+2)"
        sql = cmd[-1]
        assert env is not None and env.get("PGPASSWORD") == "super_secret_pw"
        assert "super_secret_pw" not in " ".join(cmd)
        if "server_version_num" in sql:
            return "160004"
        if "server_version;" in sql:
            return "16.4"
        if "PostGIS_Full_Version" in sql:
            return 'POSTGIS="3.4.3"'
        return "PostgreSQL 16.4 on x86_64"

    with (
        patch(
            "check_pg_compat.shutil.which",
            side_effect=lambda t: f"/usr/lib/postgresql/16/bin/{t}",
        ),
        patch("check_pg_compat._run_tool", side_effect=fake_run),
    ):
        report = verify_live_environment(
            "postgresql://geobal_ci:super_secret_pw@localhost:5432/postgres",
            expected_major=16,
        )
    assert report["compatible"] is True
    assert "super_secret_pw" not in repr(report)


def test_scripts_enforce_explicit_bash_encryption_metadata_and_no_suppression() -> None:
    backup = BACKUP_SH.read_text(encoding="utf-8")
    restore = RESTORE_SH.read_text(encoding="utf-8")
    drill = DRILL_SH.read_text(encoding="utf-8")

    # Mandatory encryption (plaintext fallback removed)
    assert "Encryption is mandatory" in backup
    assert "PLAINTEXT logical backup" not in backup
    assert "exit 2" in backup
    for field in (
        '"schema_version": "${SCHEMA_VERSION}"',
        '"pg_dump_version": "${PG_DUMP_VERSION}"',
        '"server_version": "${SERVER_VERSION}"',
        '"encrypted": ${ENCRYPTED}',
        '"off_host_uploaded": false',
        '"restore_verified": false',
    ):
        assert field in backup

    # Never silence transaction_timeout or strip statements from dump archives
    for text in (backup, restore, drill):
        assert "transaction_timeout" not in text
        assert re.search(r"\bsed\s", text) is None

    # Strict restore ordering: checksum BEFORE decrypt, --exit-on-error, trap cleanup
    assert restore.index("sha256sum -c") < restore.index("openssl enc -d")
    assert restore.index("openssl enc -d") < restore.index("--exit-on-error")
    assert "trap cleanup EXIT" in restore
    assert "unset PGPASSWORD" in restore

    # Drill enforces PG 16 gate, mandatory encryption negative test, tamper -> empty DB,
    # FK join across all 6 tables, source-DB immutability, plaintext cleanup, key non-leakage
    for token in (
        'bash "${BACKUP_SCRIPT}"',
        'bash "${RESTORE_SCRIPT}"',
        "--expected-major 16",
        "NO_KEY_EXIT",
        "TAMPER_EXIT",
        "DST_EMPTY_CNT",
        "DST_FK_JOIN",
        "SRC_BEFORE",
        "SRC_AFTER",
        "RESTORE_SECONDS",
        '"pg_dump_version": "16\\.',
        '"server_version": "16\\.',
        "grep -qF \"${KEY_MATERIAL}\"",
    ):
        assert token in drill


def test_backup_sh_refuses_missing_encryption_key_live(tmp_path: Path) -> None:
    bash_exe = _find_bash()
    if bash_exe is None:
        pytest.skip("bash not available on host")

    env = os.environ.copy()
    env["DATABASE_URL"] = "postgresql://geobal_ci:ci_only@localhost:5432/postgres"
    env.pop("BACKUP_ENCRYPTION_KEY_FILE", None)
    env.pop("BACKUP_ENCRYPTION_PASSPHRASE", None)
    out_dir = tmp_path / "should_stay_empty"
    proc = subprocess.run(  # noqa: S603
        [bash_exe, str(BACKUP_SH), str(out_dir)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    assert proc.returncode == 2
    assert "Encryption is mandatory" in proc.stderr
    assert not out_dir.exists() or list(out_dir.iterdir()) == []


def test_ci_workflow_pins_pg16_and_preserves_six_independent_jobs() -> None:
    ci_text = CI_YML.read_text(encoding="utf-8")
    for job_key in (
        "  frontend:",
        "  backend-static-and-unit:",
        "  postgres-migrations:",
        "  backup-restore-drill:",
        "  redis-worker-reliability:",
        "  supply-chain-security:",
    ):
        assert job_key in ci_text

    # Confirm backup-restore-drill pins PG 16 and runs compatibility verifier before drill
    backup_start = ci_text.index("  backup-restore-drill:")
    redis_start = ci_text.index("  redis-worker-reliability:")
    backup_block = ci_text[backup_start:redis_start]
    assert "postgresql-client-16" in backup_block
    assert "/usr/lib/postgresql/16/bin" in backup_block
    assert "postgis/postgis:16-3.4" in backup_block
    assert "scripts/check_pg_compat.py --expected-major 16" in backup_block
    assert "bash ../../infrastructure/database/run_backup_restore_drill.sh" in backup_block
    assert "continue-on-error" not in backup_block
    assert backup_block.index("check_pg_compat.py") < backup_block.index(
        "run_backup_restore_drill.sh"
    )

    # Confirm redis-worker-reliability remains isolated without continue-on-error masking
    supply_start = ci_text.index("  supply-chain-security:")
    redis_block = ci_text[redis_start:supply_start]
    assert "tests/test_redis_worker_reliability.py" in redis_block
    assert "continue-on-error" not in redis_block
