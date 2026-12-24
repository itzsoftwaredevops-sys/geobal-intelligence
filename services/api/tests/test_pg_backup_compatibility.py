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
INSTALL_PG16_SH = REPO_ROOT / "infrastructure" / "database" / "install_pg16_clients.sh"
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

    # Confirm backup-restore-drill invokes dedicated PG 16 installer, compatibility gate, and drill
    backup_start = ci_text.index("  backup-restore-drill:")
    redis_start = ci_text.index("  redis-worker-reliability:")
    backup_block = ci_text[backup_start:redis_start]
    assert "bash ../../infrastructure/database/install_pg16_clients.sh" in backup_block
    assert "scripts/check_pg_compat.py --expected-major 16" in backup_block
    assert "bash ../../infrastructure/database/run_backup_restore_drill.sh" in backup_block
    assert "continue-on-error" not in backup_block
    assert backup_block.index("install_pg16_clients.sh") < backup_block.index(
        "check_pg_compat.py"
    )
    assert backup_block.index("check_pg_compat.py") < backup_block.index(
        "run_backup_restore_drill.sh"
    )

    # Confirm redis-worker-reliability remains isolated without continue-on-error masking
    supply_start = ci_text.index("  supply-chain-security:")
    redis_block = ci_text[redis_start:supply_start]
    assert "tests/test_redis_worker_reliability.py" in redis_block
    assert "continue-on-error" not in redis_block


def test_install_pg16_script_noninteractive_gpg_and_security_invariants() -> None:
    installer = INSTALL_PG16_SH.read_text(encoding="utf-8")

    for required in (
        "umask 077",
        "mktemp -d",
        "trap cleanup EXIT",
        'curl -fsSL --retry 3 --retry-delay 2 -o "${tmp_asc}" "${PGDG_KEY_URL}"',
        "chmod 600",
        'gpg --batch --yes --no-tty --dearmor --output "${tmp_gpg}" "${tmp_asc}"',
        'install -d -m 0755 "${PGDG_KEYRING_DIR}"',
        'install -m 0644 "${tmp_gpg}" "${PGDG_KEYRING}"',
        '[[ ! -s "${PGDG_KEYRING}" || ! -r "${PGDG_KEYRING}" ]]',
        'rm -f "${tmp_asc}" "${tmp_gpg}"',
        "signed-by=${PGDG_KEYRING}",
        "postgresql-client-16",
        "postgis/postgis:16-3.4",
        "--network host",
        "-e PGPASSWORD",
        "-v /tmp:/tmp",
    ):
        assert required in installer

    code_only = "\n".join(
        line for line in installer.splitlines() if not line.lstrip().startswith("#")
    )
    for forbidden in (
        "/dev/tty",
        "| gpg",
        "| sudo gpg",
        "--allow-unauthenticated",
        "trusted=yes",
        "AllowInsecureRepositories",
        "transaction_timeout",
        "-e PGPASSWORD=",
    ):
        assert forbidden not in code_only
    assert re.search(r"\bsed\s", code_only) is None


def test_install_pg16_pgdg_failure_falls_back_to_verified_docker_wrappers(
    tmp_path: Path,
) -> None:
    bash_exe = _find_bash()
    if bash_exe is None:
        pytest.skip("bash not available on host")

    stubs = tmp_path / "stubs"
    stubs.mkdir()
    native_dir = tmp_path / "native_pg16"
    native_dir.mkdir()
    wrap_dir = tmp_path / "wrap_pg16"
    gh_path = tmp_path / "github_path"
    os_release = tmp_path / "os-release"
    os_release.write_text('VERSION_CODENAME="resolute"\n', encoding="utf-8")

    # Stubs: curl/gpg/install succeed, apt-get fails (simulating unavailable PGDG package)
    (stubs / "curl").write_text("#!/usr/bin/env bash\necho KEYDATA > \"$7\"\n", encoding="utf-8")
    (stubs / "gpg").write_text("#!/usr/bin/env bash\necho GPGDATA > \"$6\"\n", encoding="utf-8")
    (stubs / "apt-get").write_text("#!/usr/bin/env bash\nexit 1\n", encoding="utf-8")
    (stubs / "docker").write_text(
        "#!/usr/bin/env bash\n"
        'if [[ "$1" == "info" ]]; then exit 0; fi\n'
        'for arg in "$@"; do\n'
        '  case "$arg" in\n'
        '    pg_dump|pg_restore|psql) tool="$arg" ;;\n'
        "  esac\n"
        "done\n"
        'if [[ "$*" == *"--version"* ]]; then\n'
        '  echo "${tool} (PostgreSQL) 16.4 (Debian 16.4-1.pgdg110+2)"\n'
        "  exit 0\n"
        "fi\n"
        'if [[ -n "${PGPASSWORD:-}" ]]; then hp=yes; else hp=no; fi\n'
        'echo "WRAP_OK tool=${tool} has_pw=${hp}"\n',
        encoding="utf-8",
    )
    for stub in stubs.iterdir():
        stub.chmod(0o755)

    env = os.environ.copy()
    env.update(
        {
            "PATH": f"{stubs}{os.pathsep}{env.get('PATH', '')}",
            "PG16_NATIVE_BIN_DIR": native_dir.as_posix(),
            "PG16_WRAP_DIR": wrap_dir.as_posix(),
            "PGDG_KEYRING_DIR": (tmp_path / "pgdg").as_posix(),
            "PGDG_KEYRING": (tmp_path / "pgdg" / "apt.postgresql.org.gpg").as_posix(),
            "PGDG_LIST": (tmp_path / "pgdg.list").as_posix(),
            "OS_RELEASE_FILE": os_release.as_posix(),
            "PG16_SUDO": "",
            "GITHUB_PATH": gh_path.as_posix(),
        }
    )

    proc = subprocess.run(  # noqa: S603
        [bash_exe, str(INSTALL_PG16_SH)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    assert f"SELECTED_PG16_BIN_DIR={wrap_dir.as_posix()}" in proc.stdout
    assert gh_path.read_text(encoding="utf-8").strip() == wrap_dir.as_posix()
    for tool in ("pg_dump", "pg_restore", "psql"):
        wrapper = wrap_dir / tool
        assert wrapper.exists()
        w_text = wrapper.read_text(encoding="utf-8")
        assert "-e PGPASSWORD" in w_text
        assert "-e PGPASSWORD=" not in w_text
        assert "--network host" in w_text
        assert '"$@"' in w_text

    # Confirm wrapper forwards PGPASSWORD via env without leaking value into stdout/stderr
    env["PGPASSWORD"] = "super_secret_wrap_pw"  # noqa: S105
    w_proc = subprocess.run(  # noqa: S603
        [bash_exe, str(wrap_dir / "psql"), "-Atc", "SELECT 1;"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    assert w_proc.returncode == 0, w_proc.stderr
    assert "WRAP_OK tool=psql has_pw=yes" in w_proc.stdout
    assert "super_secret_wrap_pw" not in w_proc.stdout
    assert "super_secret_wrap_pw" not in w_proc.stderr


def test_install_pg16_rejects_pg17_and_fails_explicitly_without_docker(tmp_path: Path) -> None:
    bash_exe = _find_bash()
    if bash_exe is None:
        pytest.skip("bash not available on host")

    stubs = tmp_path / "stubs"
    stubs.mkdir()
    native_dir = tmp_path / "native_pg17"
    native_dir.mkdir()
    for tool in ("pg_dump", "pg_restore", "psql"):
        bin_file = native_dir / tool
        bin_file.write_text(
            f"#!/usr/bin/env bash\necho '{tool} (PostgreSQL) 17.2'\n",
            encoding="utf-8",
        )
        bin_file.chmod(0o755)

    (stubs / "curl").write_text("#!/usr/bin/env bash\nexit 1\n", encoding="utf-8")
    (stubs / "gpg").write_text("#!/usr/bin/env bash\nexit 1\n", encoding="utf-8")
    (stubs / "apt-get").write_text("#!/usr/bin/env bash\nexit 1\n", encoding="utf-8")
    (stubs / "docker").write_text("#!/usr/bin/env bash\nexit 1\n", encoding="utf-8")
    for stub in stubs.iterdir():
        stub.chmod(0o755)

    gh_path = tmp_path / "github_path"
    env = os.environ.copy()
    env.update(
        {
            "PATH": f"{stubs}{os.pathsep}{env.get('PATH', '')}",
            "PG16_NATIVE_BIN_DIR": native_dir.as_posix(),
            "PG16_WRAP_DIR": (tmp_path / "wrap_pg16").as_posix(),
            "PGDG_KEYRING_DIR": (tmp_path / "pgdg").as_posix(),
            "PGDG_KEYRING": (tmp_path / "pgdg" / "apt.postgresql.org.gpg").as_posix(),
            "PGDG_LIST": (tmp_path / "pgdg.list").as_posix(),
            "OS_RELEASE_FILE": (tmp_path / "os-release").as_posix(),
            "PG16_SUDO": "",
            "GITHUB_PATH": gh_path.as_posix(),
        }
    )

    proc = subprocess.run(  # noqa: S603
        [bash_exe, str(INSTALL_PG16_SH)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert proc.returncode == 1
    assert "unexpected version" in proc.stderr
    assert "Docker daemon unavailable" in proc.stderr
    assert "Neither native PGDG postgresql-client-16 nor Docker" in proc.stderr
    assert not gh_path.exists()
