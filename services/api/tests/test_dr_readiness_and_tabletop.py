"""Phase 22 Track B6: Deterministic DR readiness, backup manifest parity, and tabletop tests.

NOTE: These tests exercise synthetic local fixtures, SQLite parity snapshots, in-memory
Redis command fakes, and local filesystem storage ONLY. They do NOT prove live PostgreSQL
16 + PostGIS 3.4 restoration, real cloud off-host durability, or Redis 7 disk persistence.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from pathlib import Path
from typing import Any

import pytest
from app.adapters.queue import BackgroundJob, RedisTaskQueue, _entry_digest
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.core.observability import MetricsRegistry
from app.db.models import AccountDeletionRequest, User
from app.services.backup_drill import run_sqlite_backup_and_restore_drill
from app.services.offhost_backup import BackupLifecycleState, OffHostBackupCoordinator
from app.services.privacy import _scrub_user_database_records
from app.worker import TaskRegistry, WorkerRunner
from redis.exceptions import ConnectionError as RedisConnectionError
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKUP_SH = REPO_ROOT / "infrastructure" / "database" / "backup.sh"
ROLES_SQL = REPO_ROOT / "infrastructure" / "database" / "templates" / "least_privilege_roles.sql"


def _write_backup_sh_style_artifact(
    directory: Path,
    *,
    name: str = "geobal_20261225T120000Z.dump.enc",
    payload: bytes = b"Salted__synthetic-pg-dump-b6",
    encrypted: bool = True,
    encryption_algorithm: str = "aes-256-cbc-pbkdf2-sha256",
    tamper_sha256: bool = False,
) -> tuple[Path, Path, Path, str]:
    enc = directory / name
    sha = directory / f"{name}.sha256"
    meta = directory / f"{name}.meta.json"
    enc.write_bytes(payload)
    digest = hashlib.sha256(payload).hexdigest().lower()
    recorded_sha = ("f" * 64) if tamper_sha256 else digest
    sha.write_text(f"{recorded_sha}  {name}\n", encoding="utf-8")
    meta.write_text(
        json.dumps(
            {
                "backup_type": "logical_pg_dump_custom",
                "artifact": name,
                "timestamp_utc": "20261225T120000Z",
                "schema_version": "20261223_0002",
                "pg_dump_version": "16.16",
                "server_version": "16.4",
                "encrypted": encrypted,
                "encryption_algorithm": encryption_algorithm,
                "sha256": recorded_sha,
                "size_bytes": len(payload),
                "off_host_uploaded": False,
                "restore_verified": False,
            }
        ),
        encoding="utf-8",
    )
    return enc, sha, meta, digest


class _FailingStorage:
    """Minimal ObjectStorageBackend fake that simulates off-host outage or corruption."""

    def __init__(self, *, fail_put: bool = False, corrupt_get: bool = False) -> None:
        self.fail_put = fail_put
        self.corrupt_get = corrupt_get
        self._store: dict[str, tuple[bytes, str, dict[str, str]]] = {}

    def health_check(self) -> Any:
        raise NotImplementedError

    def head_object(self, object_key: str) -> dict[str, Any] | None:
        item = self._store.get(object_key)
        if item is None:
            return None
        data, ctype, meta = item
        return {
            "content_length": len(data),
            "content_type": ctype,
            "etag": hashlib.sha256(data).hexdigest(),
            "metadata": dict(meta),
        }

    def put_bytes(
        self,
        object_key: str,
        content: bytes,
        content_type: str,
        *,
        metadata: dict[str, str] | None = None,
    ) -> str:
        if self.fail_put:
            raise OSError("simulated off-host outage (HTTP_503)")
        self._store[object_key] = (content, content_type, dict(metadata or {}))
        return object_key

    def get_bytes(self, object_key: str, *, expected_sha256: str | None = None) -> bytes:
        data = self._store[object_key][0]
        if self.corrupt_get and object_key.endswith(".dump.enc"):
            data = b"CORRUPTED" + data[9:]
        if (
            expected_sha256 is not None
            and hashlib.sha256(data).hexdigest().lower() != expected_sha256.lower()
        ):
            raise ValueError("Downloaded object SHA-256 mismatch")
        return data

    def delete(self, object_key: str) -> None:
        self._store.pop(object_key, None)

    def presign_url(self, object_key: str, method: str = "GET", expires_in: int = 900) -> str:
        return f"mock://{object_key}?method={method}&expires_in={expires_in}"


def test_backup_sh_manifest_matches_offhost_backup_coordinator(tmp_path: Path) -> None:
    """B6 contract parity: backup.sh .meta.json fields satisfy OffHostBackupCoordinator."""
    backup_sh_text = BACKUP_SH.read_text(encoding="utf-8")
    for required_field in (
        '"backup_type": "logical_pg_dump_custom"',
        '"encrypted": ${ENCRYPTED}',
        '"encryption_algorithm": "aes-256-cbc-pbkdf2-sha256"',
        '"sha256": "${DIGEST}"',
        '"size_bytes": ${SIZE_BYTES}',
        '"off_host_uploaded": false',
        '"restore_verified": false',
    ):
        assert required_field in backup_sh_text

    # Feed backup.sh-shaped synthetic manifest through all 7 off-host verification states.
    enc, sha, meta, digest = _write_backup_sh_style_artifact(tmp_path)
    store = LocalFilesystemStorageAdapter(tmp_path / "remote_mock")
    res = OffHostBackupCoordinator(store).execute_offhost_backup(
        enc,
        sha,
        meta,
        restore_verifier=lambda p, m: hashlib.sha256(p.read_bytes()).hexdigest() == m["sha256"],
    )
    assert res.state == BackupLifecycleState.RESTORE_VERIFIED
    assert res.off_host_uploaded is True
    assert res.remote_verified is True
    assert res.restore_verified is True
    assert res.remote_sha256 == digest


def test_dr_tabletop_automated_scenarios_ex02_to_ex05_and_sqlite_parity(tmp_path: Path) -> None:
    """DETERMINISTIC AUTOMATED TEST: DR-EX-02, DR-EX-03, DR-EX-04, DR-EX-05 + SQLite parity."""
    store = LocalFilesystemStorageAdapter(tmp_path / "ok_store")

    # DR-EX-02: Corrupted local backup checksum refused before upload
    enc2, sha2, meta2, _ = _write_backup_sh_style_artifact(
        tmp_path, name="corrupt.dump.enc", tamper_sha256=True
    )
    res2 = OffHostBackupCoordinator(store).execute_offhost_backup(enc2, sha2, meta2)
    assert res2.state == BackupLifecycleState.FAILED
    assert res2.off_host_uploaded is False

    # DR-EX-03: Missing encryption algorithm / unencrypted artifact refused
    enc3, sha3, meta3, _ = _write_backup_sh_style_artifact(
        tmp_path, name="unenc.dump.enc", encrypted=False, encryption_algorithm=""
    )
    res3 = OffHostBackupCoordinator(store).execute_offhost_backup(enc3, sha3, meta3)
    assert res3.state == BackupLifecycleState.FAILED
    assert res3.off_host_uploaded is False

    # DR-EX-04: Off-host storage outage -> FAILED, zero false success
    enc4, sha4, meta4, _ = _write_backup_sh_style_artifact(tmp_path, name="outage.dump.enc")
    res4 = OffHostBackupCoordinator(_FailingStorage(fail_put=True)).execute_offhost_backup(
        enc4, sha4, meta4
    )
    assert res4.state == BackupLifecycleState.FAILED
    assert res4.off_host_uploaded is False
    assert res4.remote_verified is False

    # DR-EX-05: Remote object checksum mismatch -> FAILED, restore_verified=False
    enc5, sha5, meta5, _ = _write_backup_sh_style_artifact(tmp_path, name="rembad.dump.enc")
    res5 = OffHostBackupCoordinator(_FailingStorage(corrupt_get=True)).execute_offhost_backup(
        enc5, sha5, meta5
    )
    assert res5.state == BackupLifecycleState.FAILED
    assert res5.remote_verified is False
    assert res5.restore_verified is False

    # Synthetic SQLite online snapshot + SHA-256 + row-parity drill (NOT PostgreSQL/PostGIS)
    src_db = tmp_path / "synthetic.sqlite3"
    conn = sqlite3.connect(str(src_db))
    conn.execute("CREATE TABLE demo (id INTEGER PRIMARY KEY, label TEXT)")
    conn.execute("INSERT INTO demo (label) VALUES ('synthetic-row')")
    conn.commit()
    conn.close()
    drill = run_sqlite_backup_and_restore_drill(src_db, tmp_path / "sqlite_drill")
    assert drill.checksum_verified is True
    assert drill.parity_verified is True
    assert drill.source_table_counts == {"demo": 1}
    assert drill.restored_table_counts == {"demo": 1}


def test_dr_tabletop_automated_scenarios_ex06_ex07_ex08_ex11(db_session: Session) -> None:
    """DETERMINISTIC AUTOMATED TEST: DR-EX-06, DR-EX-07, DR-EX-08, DR-EX-11."""
    from datetime import UTC, datetime

    # DR-EX-11: Privacy deletion records explicit pending DR-003 backup expiry note
    user = User(email="b6-del@example.invalid", password_hash="h", status="ACTIVE")  # noqa: S106
    db_session.add(user)
    db_session.flush()
    summary = _scrub_user_database_records(db_session, user, datetime.now(UTC))
    assert "DR-003" in str(summary["backups_manual_expiry_policy"])
    req = AccountDeletionRequest(
        user_id=user.id,
        status="PARTIAL_FAILURE",
        total_objects=1,
        pending_object_keys=["orgs/b6/img.png"],
        db_scrubbed=True,
    )
    db_session.add(req)
    db_session.commit()

    # DR-EX-06: Volatile Redis wipe does NOT lose PostgreSQL AccountDeletionRequest
    from tests.test_redis_durability_and_observability import _FakeRedisListHash

    q = RedisTaskQueue("redis://127.0.0.1:1/0")
    fake = _FakeRedisListHash()
    q._client = fake
    q.enqueue(BackgroundJob(task_name="privacy.process_account_deletion", payload={"k": "v"}))
    fake.lists.clear()
    fake.hashes.clear()
    assert q.queue_depth() == 0
    assert db_session.get(AccountDeletionRequest, req.id) is not None

    # DR-EX-07 & DR-EX-08: ACK failure leaves job in processing; abandoned recovery recovers it
    reg = TaskRegistry()
    reg.register("task.ok", lambda _p: {"ok": True})
    metrics = MetricsRegistry()
    runner = WorkerRunner(queue=q, registry=reg, metrics=metrics)
    j = BackgroundJob(task_name="task.ok", payload={"id": "ack-loss"}, max_attempts=3)
    q.enqueue(j)
    fake.fail_lrem = RedisConnectionError("redis down on ACK")
    assert runner.process_one() is True
    fake.fail_lrem = None
    assert q.processing_depth() == 1
    assert 'outcome="ack_failed"' in metrics.render_prometheus_text()
    raw_in_proc = fake.lists[q.processing_name][0]
    fake.hashes[q.processing_meta_key][_entry_digest(raw_in_proc)] = str(time.time() - 400)
    assert q.requeue_abandoned(visibility_timeout_seconds=300) == 1
    assert q.processing_depth() == 0 and q.queue_depth() == 1


def test_least_privilege_role_template_recovery_invariants() -> None:
    """Confirm recovery reassignment excludes PostGIS extension-owned objects."""
    sql = ROLES_SQL.read_text(encoding="utf-8")
    assert "d.deptype = 'e'" in sql
    assert "d.objid IS NULL" in sql
    assert "CREATE EXTENSION IF NOT EXISTS postgis;" in sql
    assert sql.count("NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION") == 6
    assert "WITH PASSWORD" not in sql.upper()
    assert pytest.approx(6) == len(
        [
            line
            for line in sql.splitlines()
            if line.strip().startswith("CREATE ROLE __GEOBAL_")
        ]
    )
