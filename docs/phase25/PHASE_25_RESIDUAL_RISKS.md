# GEOBAL INTELLIGENCE — Phase 25 Residual Risks

## 1. Open Technical & Supply-Chain Risks

| ID | Risk Description | Severity | Disposition |
| --- | --- | --- | --- |
| `RR-25-01` | Pillow `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` upstream-unfixed in `pillow==13.0.0` | High | `SEC-001` hold **ACTIVE**; visible in unwaived CI audit; `PIL.ImageMath` blocked; JPEG/PNG/WEBP magic-byte allowlist enforced |
| `RR-25-02` | `minio/minio:latest` & `minio/mc:latest` Docker Hub HTTP 404 | High | Open (`INF-001`); awaiting owner decision on S3-compatible provider |
| `RR-25-03` | `external_storage_provider_verified = false` | High | Open; requires authorized provider credentials & live compatibility suite |
| `RR-25-04` | `external_off_host_backup_verified = false` | High | Open; encrypted backups verified only locally/ephemerally in CI |
| `RR-25-05` | Production RPO/RTO & WAL archiving unverified | High | Open; current drill covers logical `pg_dump` only, not PITR/WAL |
| `RR-25-06` | `geobal_internal` compose network omits `internal: true` for dev loopback ports | Medium | Accepted for local dev only; production requires VPC/network policies |
| `RR-25-07` | Subprocess isolation is not a full OS/VM sandbox | Medium | Mitigated in depth by container cgroups, `read_only`, `cap_drop: ALL`, `no-new-privileges`, non-root `uid=10001` |
| `RR-25-08` | `AES-256-CBC` + `HMAC-SHA256` is Encrypt-then-MAC, not native AEAD (`AES-GCM`) | Low-Med | Explicitly recorded as `encryption_authenticated: false` in v2.0 manifest |
| `RR-25-09` | Pre-existing MyPy untyped `pk_rows` in `services/api/scripts/verify_pg_migration_lifecycle.py:301` | Low | Outside Phase 25 scope; CI runs `mypy app` |
| `RR-25-10` | `CROPVISION_MODEL_STATUS = NOT_TRAINED` | Critical (for product) | Deferred to Phase 26 (not authorized in Phase 25) |

## 2. Governance Summary

- **Operational blockers closed in Phase 25:** `0 / 16` (`16 / 16` remain `OPEN`)
- **SEC-001 Hold:** `ACTIVE`
- **Controlled Pilot:** `BLOCKED` (`PILOT_AUTHORIZATION = DENIED`)
- **Production GA:** `NO_GO`
- **`v1.0.0` Eligible:** `false`
- **Total Phase 25 Spend:** `USD 0.00`
