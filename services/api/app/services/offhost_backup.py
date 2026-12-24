"""Provider-neutral off-host encrypted backup upload, verification, and retention state machine.

This module intentionally does NOT modify backup encryption formats (handled by
infrastructure/database/backup.sh) and never performs external network calls on its own.
Callers must supply an approved ObjectStorageBackend implementation.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Any

from app.adapters.storage import (
    ObjectStorageBackend,
    S3ObjectStorageAdapter,
    validate_object_key,
)

logger = logging.getLogger("geobal.offhost_backup")

_URL_RE = re.compile(r"https?://[^\s'\"]+")
_AMZ_PARAM_RE = re.compile(
    r"(X-Amz-(?:Signature|Credential|Security-Token)=)[^&\s'\"]+",
    re.IGNORECASE,
)
_AKIA_RE = re.compile(r"\bAKIA[A-Z0-9]{8,}\b")
_KV_SECRET_RE = re.compile(
    r"(?i)\b(secret|password|access_key|secret_access_key|token|passphrase)\s*([=:])\s*[^\s,;'\"]+"
)


class BackupLifecycleState(StrEnum):
    """Explicit 7-stage backup verification state machine plus terminal failure."""

    LOCAL_BACKUP_CREATED = "LOCAL_BACKUP_CREATED"
    LOCAL_BACKUP_ENCRYPTED = "LOCAL_BACKUP_ENCRYPTED"
    LOCAL_CHECKSUM_VERIFIED = "LOCAL_CHECKSUM_VERIFIED"
    REMOTE_UPLOAD_PENDING = "REMOTE_UPLOAD_PENDING"
    REMOTE_UPLOAD_COMPLETE = "REMOTE_UPLOAD_COMPLETE"
    REMOTE_OBJECT_VERIFIED = "REMOTE_OBJECT_VERIFIED"
    RESTORE_VERIFIED = "RESTORE_VERIFIED"
    FAILED = "FAILED"


@dataclass
class OffHostBackupResult:
    """Audit record for a single off-host backup attempt."""

    state: BackupLifecycleState
    state_history: list[BackupLifecycleState] = field(default_factory=list)
    off_host_uploaded: bool = False
    remote_verified: bool = False
    restore_verified: bool = False
    duplicate_reused: bool = False
    multipart_used: bool = False
    multipart_aborted: bool = False
    local_sha256: str = ""
    remote_sha256: str = ""
    size_bytes: int = 0
    encryption_algorithm: str = ""
    remote_object_key: str = ""
    manifest_object_key: str = ""
    remote_verified_at: str | None = None
    restore_verified_at: str | None = None
    error_summary: str | None = None

    def transition(self, next_state: BackupLifecycleState) -> None:
        self.state = next_state
        self.state_history.append(next_state)


@dataclass(frozen=True)
class RetentionPruneResult:
    """Result of applying a retention prune against remote storage."""

    requested_keys: list[str]
    deleted_keys: list[str]
    failed_keys: dict[str, str]
    all_deleted: bool


def redact_storage_secrets(text: str) -> str:
    """Strip URLs, presigned signatures, access key IDs, and credential pairs from text."""
    redacted = _URL_RE.sub("[REDACTED_URL]", text)
    redacted = _AMZ_PARAM_RE.sub(r"\1[REDACTED]", redacted)
    redacted = _AKIA_RE.sub("[REDACTED_KEY_ID]", redacted)
    redacted = _KV_SECRET_RE.sub(r"\1\2[REDACTED]", redacted)
    return redacted


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().lower()


def _read_expected_checksum(checksum_path: Path) -> str:
    raw = checksum_path.read_text(encoding="utf-8").strip()
    if not raw:
        raise ValueError("Checksum file is empty")
    return raw.split()[0].lower()


def _parse_iso_utc(raw: str) -> datetime:
    normalized = raw.strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


RestoreVerifier = Callable[[Path, dict[str, Any]], bool]


class OffHostBackupCoordinator:
    """Coordinates encrypted backup upload, independent remote verification, and retention."""

    def __init__(
        self,
        storage: ObjectStorageBackend,
        *,
        prefix: str = "backups/postgres",
        multipart_threshold_bytes: int = 8 * 1024 * 1024,
        multipart_chunk_bytes: int = 5 * 1024 * 1024,
    ) -> None:
        if multipart_threshold_bytes < 1 or multipart_chunk_bytes < 1:
            raise ValueError("Multipart thresholds and chunk sizes must be positive")
        self.storage = storage
        self.prefix = prefix.strip("/")
        self.multipart_threshold_bytes = multipart_threshold_bytes
        self.multipart_chunk_bytes = multipart_chunk_bytes

    def _remote_keys(self, artifact_name: str) -> tuple[str, str]:
        object_key = validate_object_key(f"{self.prefix}/{artifact_name}")
        manifest_key = validate_object_key(f"{self.prefix}/{artifact_name}.meta.json")
        return object_key, manifest_key

    def _check_existing_verified_duplicate(
        self,
        remote_key: str,
        manifest_key: str,
        *,
        expected_sha256: str,
        expected_size: int,
        expected_algorithm: str,
    ) -> bool:
        try:
            obj_head = self.storage.head_object(remote_key)
            meta_head = self.storage.head_object(manifest_key)
            if obj_head is None or meta_head is None:
                return False
            if int(obj_head.get("content_length", -1)) != expected_size:
                return False
            raw_manifest = self.storage.get_bytes(manifest_key)
            remote_manifest = json.loads(raw_manifest.decode("utf-8"))
        except (OSError, ValueError, json.JSONDecodeError, UnicodeDecodeError):
            return False
        return (
            remote_manifest.get("encrypted") is True
            and str(remote_manifest.get("sha256", "")).lower() == expected_sha256
            and int(remote_manifest.get("size_bytes", -1)) == expected_size
            and str(remote_manifest.get("encryption_algorithm", "")) == expected_algorithm
        )

    def _upload_artifact(
        self,
        remote_key: str,
        payload: bytes,
        obj_metadata: dict[str, str],
        result: OffHostBackupResult,
    ) -> bool:
        if len(payload) > self.multipart_threshold_bytes and isinstance(
            self.storage, S3ObjectStorageAdapter
        ):
            result.multipart_used = True
            upload_id = self.storage.create_multipart_upload(
                remote_key,
                "application/octet-stream",
                metadata=obj_metadata,
            )
            parts: list[tuple[int, str]] = []
            try:
                part_number = 1
                for offset in range(0, len(payload), self.multipart_chunk_bytes):
                    chunk = payload[offset : offset + self.multipart_chunk_bytes]
                    etag = self.storage.upload_part(remote_key, upload_id, part_number, chunk)
                    parts.append((part_number, etag))
                    part_number += 1
                self.storage.complete_multipart_upload(remote_key, upload_id, parts)
                return True
            except Exception as exc:
                try:
                    self.storage.abort_multipart_upload(remote_key, upload_id)
                    result.multipart_aborted = True
                except Exception as abort_exc:
                    logger.warning(
                        "multipart_abort_failed",
                        extra={"extra_fields": {"error_type": type(abort_exc).__name__}},
                    )
                result.error_summary = redact_storage_secrets(
                    f"multipart upload failed ({type(exc).__name__}: {exc})"
                )
                return False

        self.storage.put_bytes(
            remote_key,
            payload,
            "application/octet-stream",
            metadata=obj_metadata,
        )
        return True

    def verify_remote_backup(
        self,
        remote_key: str,
        manifest_key: str,
        *,
        expected_sha256: str,
        expected_size: int,
        expected_algorithm: str,
    ) -> tuple[bool, bytes, dict[str, Any], str | None]:
        """Independently verify remote existence, metadata, manifest, and downloaded digest."""
        obj_head = self.storage.head_object(remote_key)
        if obj_head is None:
            return False, b"", {}, "remote encrypted object missing"

        meta_head = self.storage.head_object(manifest_key)
        if meta_head is None:
            return False, b"", {}, "remote backup manifest missing"

        if int(obj_head.get("content_length", -1)) != expected_size:
            return False, b"", {}, "remote object size mismatch"

        obj_meta = obj_head.get("metadata") or {}
        if str(obj_meta.get("encrypted", "")).lower() != "true":
            return False, b"", {}, "remote object encryption flag missing or false"
        if str(obj_meta.get("encryption", "")) != expected_algorithm:
            return False, b"", {}, "remote object encryption algorithm mismatch"
        if str(obj_meta.get("sha256", "")).lower() != expected_sha256:
            return False, b"", {}, "remote object sha256 metadata mismatch"

        try:
            manifest_bytes = self.storage.get_bytes(manifest_key)
            remote_manifest = json.loads(manifest_bytes.decode("utf-8"))
        except (OSError, ValueError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            return (
                False,
                b"",
                {},
                redact_storage_secrets(f"remote manifest read failed ({type(exc).__name__})"),
            )

        if remote_manifest.get("encrypted") is not True:
            return False, b"", {}, "remote manifest indicates unencrypted artifact"
        if str(remote_manifest.get("encryption_algorithm", "")) != expected_algorithm:
            return False, b"", {}, "remote manifest encryption algorithm mismatch"
        if str(remote_manifest.get("sha256", "")).lower() != expected_sha256:
            return False, b"", {}, "remote manifest sha256 mismatch"
        if int(remote_manifest.get("size_bytes", -1)) != expected_size:
            return False, b"", {}, "remote manifest size mismatch"

        try:
            downloaded = self.storage.get_bytes(remote_key)
        except OSError as exc:
            return (
                False,
                b"",
                {},
                redact_storage_secrets(f"remote download failed ({type(exc).__name__}: {exc})"),
            )

        actual_sha256 = _sha256_bytes(downloaded)
        if actual_sha256 != expected_sha256:
            return (
                False,
                b"",
                {},
                "downloaded remote artifact SHA-256 mismatch (possible corruption)",
            )

        return True, downloaded, remote_manifest, None

    def execute_offhost_backup(
        self,
        encrypted_artifact_path: Path,
        checksum_path: Path,
        metadata_path: Path,
        *,
        restore_verifier: RestoreVerifier | None = None,
        verify_dir: Path | None = None,
    ) -> OffHostBackupResult:
        """Run the full 7-state off-host backup workflow without false success states."""
        result = OffHostBackupResult(state=BackupLifecycleState.LOCAL_BACKUP_CREATED)
        result.state_history.append(BackupLifecycleState.LOCAL_BACKUP_CREATED)

        try:
            if not encrypted_artifact_path.exists():
                raise FileNotFoundError("encrypted artifact missing")
            if not checksum_path.exists():
                raise FileNotFoundError("checksum manifest missing")
            if not metadata_path.exists():
                raise FileNotFoundError("metadata manifest missing")

            local_metadata: dict[str, Any] = json.loads(
                metadata_path.read_text(encoding="utf-8")
            )
            enc_alg = str(local_metadata.get("encryption_algorithm", "")).strip()
            if local_metadata.get("encrypted") is not True or not enc_alg:
                raise ValueError("refusing off-host upload of unencrypted backup artifact")
            result.encryption_algorithm = enc_alg
            result.transition(BackupLifecycleState.LOCAL_BACKUP_ENCRYPTED)

            payload = encrypted_artifact_path.read_bytes()
            local_sha = _sha256_bytes(payload)
            expected_checksum = _read_expected_checksum(checksum_path)
            meta_sha = str(local_metadata.get("sha256", "")).strip().lower()
            if local_sha != expected_checksum or (meta_sha and local_sha != meta_sha):
                raise ValueError("local encrypted backup checksum mismatch")
            result.local_sha256 = local_sha
            result.size_bytes = len(payload)
            result.transition(BackupLifecycleState.LOCAL_CHECKSUM_VERIFIED)

            remote_key, manifest_key = self._remote_keys(encrypted_artifact_path.name)
            result.remote_object_key = remote_key
            result.manifest_object_key = manifest_key
            result.transition(BackupLifecycleState.REMOTE_UPLOAD_PENDING)

            obj_metadata = {
                "encrypted": "true",
                "encryption": enc_alg,
                "sha256": local_sha,
                "size_bytes": str(len(payload)),
            }

            if self._check_existing_verified_duplicate(
                remote_key,
                manifest_key,
                expected_sha256=local_sha,
                expected_size=len(payload),
                expected_algorithm=enc_alg,
            ):
                result.duplicate_reused = True
                result.off_host_uploaded = True
            else:
                uploaded = self._upload_artifact(remote_key, payload, obj_metadata, result)
                if not uploaded:
                    result.off_host_uploaded = False
                    result.remote_verified = False
                    result.restore_verified = False
                    result.transition(BackupLifecycleState.FAILED)
                    return result

                remote_manifest = dict(local_metadata)
                remote_manifest.update(
                    {
                        "artifact": encrypted_artifact_path.name,
                        "encrypted": True,
                        "encryption_algorithm": enc_alg,
                        "sha256": local_sha,
                        "size_bytes": len(payload),
                        "off_host_uploaded": True,
                        "remote_object_key": remote_key,
                        "restore_verified": False,
                    }
                )
                self.storage.put_bytes(
                    manifest_key,
                    json.dumps(remote_manifest, indent=2, sort_keys=True).encode("utf-8"),
                    "application/json",
                    metadata={"sha256": local_sha, "encryption": enc_alg},
                )
                result.off_host_uploaded = True

            # HTTP 200 upload completion is explicitly NOT verification or recoverability.
            result.transition(BackupLifecycleState.REMOTE_UPLOAD_COMPLETE)

            ok, downloaded, verified_manifest, err = self.verify_remote_backup(
                remote_key,
                manifest_key,
                expected_sha256=local_sha,
                expected_size=len(payload),
                expected_algorithm=enc_alg,
            )
            if not ok:
                result.remote_verified = False
                result.restore_verified = False
                result.error_summary = redact_storage_secrets(err or "remote verification failed")
                result.transition(BackupLifecycleState.FAILED)
                return result

            result.remote_sha256 = _sha256_bytes(downloaded)
            result.remote_verified = True
            result.remote_verified_at = datetime.now(UTC).isoformat()
            result.transition(BackupLifecycleState.REMOTE_OBJECT_VERIFIED)

            if restore_verifier is not None:
                if verify_dir is not None:
                    verify_dir.mkdir(parents=True, exist_ok=True)
                    target = verify_dir / f"{encrypted_artifact_path.name}.verify"
                    target.write_bytes(downloaded)
                    restored_ok = bool(restore_verifier(target, verified_manifest))
                else:
                    with tempfile.TemporaryDirectory() as tmp_dir:
                        target = Path(tmp_dir) / f"{encrypted_artifact_path.name}.verify"
                        target.write_bytes(downloaded)
                        restored_ok = bool(restore_verifier(target, verified_manifest))
                if not restored_ok:
                    result.restore_verified = False
                    result.error_summary = "isolated restore verification returned false"
                    result.transition(BackupLifecycleState.FAILED)
                    return result
                result.restore_verified = True
                result.restore_verified_at = datetime.now(UTC).isoformat()
                result.transition(BackupLifecycleState.RESTORE_VERIFIED)

            return result
        except Exception as exc:
            result.remote_verified = result.remote_verified and result.state in {
                BackupLifecycleState.REMOTE_OBJECT_VERIFIED,
                BackupLifecycleState.RESTORE_VERIFIED,
            }
            result.restore_verified = False
            result.error_summary = redact_storage_secrets(f"{type(exc).__name__}: {exc}")
            result.transition(BackupLifecycleState.FAILED)
            return result

    @staticmethod
    def select_expired_backups(
        entries: list[dict[str, Any]],
        *,
        now: datetime,
        retention_days: int,
        min_retain_count: int = 1,
    ) -> list[str]:
        """Select backup keys strictly older than retention_days beyond min_retain_count."""
        if retention_days < 0:
            raise ValueError("retention_days must be >= 0")
        if min_retain_count < 0:
            raise ValueError("min_retain_count must be >= 0")
        now_utc = now.astimezone(UTC) if now.tzinfo else now.replace(tzinfo=UTC)
        cutoff = now_utc - timedelta(days=retention_days)

        parsed_entries = sorted(
            [
                (str(item["object_key"]), _parse_iso_utc(str(item["created_at"])))
                for item in entries
            ],
            key=lambda pair: pair[1],
            reverse=True,
        )
        candidates = parsed_entries[min_retain_count:]
        # Exact boundary (created_at == cutoff) is preserved.
        return [key for key, created_at in candidates if created_at < cutoff]

    def prune_expired_backups(self, object_keys: list[str]) -> RetentionPruneResult:
        """Delete expired remote backups while reporting every failure honestly."""
        deleted: list[str] = []
        failed: dict[str, str] = {}
        for key in object_keys:
            try:
                safe_key = validate_object_key(key)
                self.storage.delete(safe_key)
                deleted.append(safe_key)
            except Exception as exc:
                failed[key] = redact_storage_secrets(f"{type(exc).__name__}: {exc}")
        return RetentionPruneResult(
            requested_keys=list(object_keys),
            deleted_keys=deleted,
            failed_keys=failed,
            all_deleted=len(failed) == 0,
        )
