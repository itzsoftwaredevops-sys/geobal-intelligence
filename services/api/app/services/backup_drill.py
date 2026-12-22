"""Pure-Python database backup, SHA-256 integrity, and restoration parity drill helper."""

from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path


@dataclass(frozen=True)
class BackupDrillResult:
    backup_path: str
    checksum_path: str
    restored_path: str
    sha256_hex: str
    checksum_verified: bool
    source_table_counts: dict[str, int]
    restored_table_counts: dict[str, int]
    parity_verified: bool
    backup_bytes: int
    executed_at: str


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _collect_sqlite_table_counts(db_path: Path) -> dict[str, int]:
    conn = sqlite3.connect(str(db_path))
    try:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
            "ORDER BY name"
        ).fetchall()
        counts: dict[str, int] = {}
        for (table_name,) in rows:
            # Table names originate strictly from sqlite_master; quote identifiers safely.
            quoted = '"' + str(table_name).replace('"', '""') + '"'
            count = conn.execute(f"SELECT COUNT(*) FROM {quoted}").fetchone()[0]  # noqa: S608
            counts[str(table_name)] = int(count)
        return counts
    finally:
        conn.close()


def verify_backup_checksum(backup_path: Path, checksum_path: Path) -> bool:
    """Verify backup file integrity against its recorded SHA-256 manifest."""
    expected = checksum_path.read_text(encoding="utf-8").strip().split()[0].lower()
    actual = _sha256_file(backup_path).lower()
    return actual == expected


def run_sqlite_backup_and_restore_drill(
    source_db_path: Path,
    backup_dir: Path,
) -> BackupDrillResult:
    """Execute a full online backup, checksum write/verify, restore, and row-parity drill."""
    if not source_db_path.exists():
        raise FileNotFoundError(f"Source database does not exist: {source_db_path}")

    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    backup_path = backup_dir / f"geobal_drill_{ts}.sqlite3"
    checksum_path = backup_dir / f"geobal_drill_{ts}.sqlite3.sha256"
    restored_path = backup_dir / f"geobal_restored_{ts}.sqlite3"

    # 1. Online consistent snapshot via SQLite backup API
    src_conn = sqlite3.connect(str(source_db_path))
    bkp_conn = sqlite3.connect(str(backup_path))
    try:
        src_conn.backup(bkp_conn)
    finally:
        bkp_conn.close()
        src_conn.close()

    # 2. Compute and persist SHA-256 checksum manifest
    sha_hex = _sha256_file(backup_path)
    checksum_path.write_text(f"{sha_hex}  {backup_path.name}\n", encoding="utf-8")

    # 3. Verify checksum before restoring
    checksum_ok = verify_backup_checksum(backup_path, checksum_path)
    if not checksum_ok:
        raise RuntimeError("Backup checksum verification failed before restore.")

    # 4. Restore into a clean target database file
    bkp_read = sqlite3.connect(str(backup_path))
    dst_conn = sqlite3.connect(str(restored_path))
    try:
        bkp_read.backup(dst_conn)
    finally:
        dst_conn.close()
        bkp_read.close()

    # 5. Verify 100% table & row-count parity
    source_counts = _collect_sqlite_table_counts(source_db_path)
    restored_counts = _collect_sqlite_table_counts(restored_path)
    parity_ok = source_counts == restored_counts

    return BackupDrillResult(
        backup_path=str(backup_path),
        checksum_path=str(checksum_path),
        restored_path=str(restored_path),
        sha256_hex=sha_hex,
        checksum_verified=checksum_ok,
        source_table_counts=source_counts,
        restored_table_counts=restored_counts,
        parity_verified=parity_ok,
        backup_bytes=backup_path.stat().st_size,
        executed_at=datetime.now(UTC).isoformat(),
    )
