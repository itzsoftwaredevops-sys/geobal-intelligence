"""PostgreSQL client/server major-version compatibility verifier (Phase 21.3).

Pure standard-library utility used by CI pre-flight checks, backup/restore scripts,
and regression tests. Never logs credentials or raw database URIs.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from urllib.parse import urlsplit, urlunsplit

_PG_TOOL_VERSION_RE = re.compile(r"\(PostgreSQL\)\s+(?P<version>(?P<major>\d+)(?:\.\d+)*)")
_SERVER_VERSION_NUM_RE = re.compile(r"^\d{6,}$")


def parse_pg_tool_version(output: str) -> tuple[int, str]:
    """Parse major version and version string from pg_dump/pg_restore/psql --version output."""
    match = _PG_TOOL_VERSION_RE.search(output.strip())
    if not match:
        raise ValueError(f"Unable to parse PostgreSQL client version from: {output.strip()!r}")
    return int(match.group("major")), match.group("version")


def parse_server_version_num(raw: str) -> int:
    """Parse PostgreSQL server_version_num (e.g. '160004') and return its major version."""
    cleaned = raw.strip()
    if not _SERVER_VERSION_NUM_RE.match(cleaned):
        raise ValueError(f"Invalid PostgreSQL server_version_num: {cleaned!r}")
    version_num = int(cleaned)
    if version_num < 100000:
        raise ValueError(f"Unsupported PostgreSQL server_version_num (< 100000): {version_num}")
    return version_num // 10000


def sanitize_pg_uri(uri: str) -> tuple[str, str | None]:
    """Strip password from a PostgreSQL URI so credentials never appear in argv or logs."""
    parts = urlsplit(uri.strip())
    if parts.scheme not in {"postgresql", "postgres"}:
        raise ValueError(f"Unsupported PostgreSQL URI scheme: {parts.scheme!r}")
    if not parts.hostname:
        raise ValueError("PostgreSQL URI is missing hostname.")

    password = parts.password
    user = parts.username or ""
    host = parts.hostname
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    netloc = f"{user}@{host}" if user else host
    if parts.port is not None:
        netloc = f"{netloc}:{parts.port}"
    safe_uri = urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))
    return safe_uri, password


def validate_pg_compatibility(
    *,
    pg_dump_version: str | None,
    pg_restore_version: str | None,
    psql_version: str | None,
    server_version_num: str | None,
    expected_major: int | None = None,
) -> dict[str, object]:
    """Validate that pg_dump, pg_restore, psql, and server share the same major version."""
    if not pg_dump_version:
        raise ValueError("Missing required PostgreSQL client utility: pg_dump.")
    if not pg_restore_version:
        raise ValueError("Missing required PostgreSQL client utility: pg_restore.")
    if not psql_version:
        raise ValueError("Missing required PostgreSQL client utility: psql.")
    if not server_version_num:
        raise ValueError("Missing PostgreSQL server_version_num.")

    dump_major, dump_ver = parse_pg_tool_version(pg_dump_version)
    restore_major, restore_ver = parse_pg_tool_version(pg_restore_version)
    psql_major, psql_ver = parse_pg_tool_version(psql_version)
    server_major = parse_server_version_num(server_version_num)

    mismatches: list[str] = []
    if dump_major != server_major:
        mismatches.append(f"pg_dump={dump_major} != server={server_major}")
    if restore_major != server_major:
        mismatches.append(f"pg_restore={restore_major} != server={server_major}")
    if psql_major != server_major:
        mismatches.append(f"psql={psql_major} != server={server_major}")

    if expected_major is not None:
        for label, actual in (
            ("pg_dump", dump_major),
            ("pg_restore", restore_major),
            ("psql", psql_major),
            ("server", server_major),
        ):
            if actual != expected_major:
                mismatches.append(f"{label}={actual} != expected={expected_major}")

    if mismatches:
        raise ValueError(
            "PostgreSQL client/server major-version mismatch: " + ", ".join(mismatches)
        )

    return {
        "compatible": True,
        "expected_major": expected_major,
        "server_major": server_major,
        "server_version_num": int(server_version_num.strip()),
        "pg_dump_major": dump_major,
        "pg_dump_version": dump_ver,
        "pg_restore_major": restore_major,
        "pg_restore_version": restore_ver,
        "psql_major": psql_major,
        "psql_version": psql_ver,
    }


def _run_tool(cmd: list[str], env: dict[str, str] | None = None) -> str:
    proc = subprocess.run(  # noqa: S603
        cmd,
        capture_output=True,
        text=True,
        check=False,
        env=env,
        timeout=30,
    )
    if proc.returncode != 0:
        err = proc.stderr.strip() or proc.stdout.strip() or f"exit {proc.returncode}"
        raise RuntimeError(f"Command {cmd[0]} failed: {err}")
    return proc.stdout.strip()


def verify_live_environment(
    pg_admin_url: str,
    expected_major: int | None = None,
) -> dict[str, object]:
    """Inspect local client binaries and live PostgreSQL server versions without leaking secrets."""
    safe_uri, password = sanitize_pg_uri(pg_admin_url)

    tools: dict[str, str | None] = {}
    tool_paths: dict[str, str | None] = {}
    for tool in ("pg_dump", "pg_restore", "psql"):
        exe = shutil.which(tool)
        tool_paths[tool] = exe
        tools[tool] = _run_tool([exe, "--version"]) if exe else None

    if not tools["pg_dump"]:
        raise ValueError("Missing required PostgreSQL client utility: pg_dump.")
    if not tools["pg_restore"]:
        raise ValueError("Missing required PostgreSQL client utility: pg_restore.")
    if not tools["psql"]:
        raise ValueError("Missing required PostgreSQL client utility: psql.")

    env = os.environ.copy()
    if password is not None:
        env["PGPASSWORD"] = password
    env["PGAPPNAME"] = "geobal-pg-compat-check"

    psql_exe = tool_paths["psql"]
    assert psql_exe is not None  # guarded above

    server_version_num = _run_tool(
        [psql_exe, safe_uri, "-Atc", "SHOW server_version_num;"],
        env=env,
    )
    server_version = _run_tool(
        [psql_exe, safe_uri, "-Atc", "SHOW server_version;"],
        env=env,
    )
    server_banner = _run_tool(
        [psql_exe, safe_uri, "-Atc", "SELECT version();"],
        env=env,
    )

    try:
        postgis_version = _run_tool(
            [psql_exe, safe_uri, "-Atc", "SELECT PostGIS_Full_Version();"],
            env=env,
        )
    except RuntimeError:
        postgis_version = "unavailable"

    report = validate_pg_compatibility(
        pg_dump_version=tools["pg_dump"],
        pg_restore_version=tools["pg_restore"],
        psql_version=tools["psql"],
        server_version_num=server_version_num,
        expected_major=expected_major,
    )
    report.update(
        {
            "server_version": server_version,
            "server_banner": server_banner,
            "postgis_full_version": postgis_version,
            "tool_paths": tool_paths,
        }
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify PostgreSQL client/server major-version compatibility."
    )
    parser.add_argument(
        "--pg-admin-url",
        default=os.environ.get("PG_ADMIN_URL", ""),
        help="PostgreSQL connection URI (defaults to PG_ADMIN_URL env var).",
    )
    parser.add_argument(
        "--expected-major",
        type=int,
        default=None,
        help="Optional required major version (e.g. 16).",
    )
    args = parser.parse_args(argv)

    if not args.pg_admin_url:
        print(
            "ERROR: --pg-admin-url or PG_ADMIN_URL environment variable is required.",
            file=sys.stderr,
        )
        return 2

    try:
        report = verify_live_environment(args.pg_admin_url, expected_major=args.expected_major)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
