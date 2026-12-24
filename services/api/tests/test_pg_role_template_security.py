"""Static security tests for Phase 22 Track A PostgreSQL least-privilege role template."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
TEMPLATE_SQL = REPO_ROOT / "infrastructure" / "database" / "templates" / "least_privilege_roles.sql"


def test_role_template_enforces_least_privilege_and_zero_secrets() -> None:
    sql = TEMPLATE_SQL.read_text(encoding="utf-8")

    # Explicit template markers & placeholders required
    for required in (
        "TEMPLATE ONLY — DO NOT EXECUTE DIRECTLY AGAINST PRODUCTION",
        "__GEOBAL_DB__",
        "__GEOBAL_OWNER_ROLE__",
        "__GEOBAL_MIGRATOR_ROLE__",
        "__GEOBAL_API_ROLE__",
        "__GEOBAL_WORKER_ROLE__",
        "__GEOBAL_READONLY_ROLE__",
        "__GEOBAL_BACKUP_ROLE__",
        "NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION",
        "REVOKE CREATE ON SCHEMA public FROM PUBLIC;",
        "spatial_ref_sys",
        "ALTER DEFAULT PRIVILEGES FOR ROLE __GEOBAL_OWNER_ROLE__",
        "has_schema_privilege('__GEOBAL_API_ROLE__', 'public', 'CREATE')",
        "has_table_privilege('__GEOBAL_READONLY_ROLE__', 'public.users', 'INSERT')",
        "has_table_privilege('__GEOBAL_BACKUP_ROLE__', 'public.users', 'DELETE')",
    ):
        assert required in sql

    # Dangerous privilege patterns and hardcoded credentials forbidden
    upper = sql.upper()
    assert "GRANT ALL PRIVILEGES ON DATABASE" not in upper
    assert "GRANT ALL ON ALL TABLES" not in upper
    assert "TRUST" not in upper
    assert "WITH PASSWORD" not in upper
    assert "SUPERUSER;" not in upper
    assert re.search(r"PASSWORD\s+'[^']+'", sql, re.IGNORECASE) is None
    assert "ALTER USER" not in upper

    # No executable hardcoded production/CI DB names outside comments
    active_lines = "\n".join(
        line for line in sql.splitlines() if not line.lstrip().startswith("--")
    )
    assert "geobal_prod" not in active_lines
    assert "geobal_ci" not in active_lines
    assert "ci_only_password" not in active_lines
