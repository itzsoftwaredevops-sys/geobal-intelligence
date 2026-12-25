# Phase 22 Track B9 — Evidence Reconciliation Matrix

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B9 — Workstream B9.1
**Date:** `2026-12-25`
**Starting Baseline:** `3cabd51d904d35b815e791650b5c11bd99cfa79f` (`3cabd51`, `main == origin/main`, clean working tree, `~2.33 GiB` free on `C:`)

> **Strict Evidence Rule:** Prior GitHub Actions CI runs (e.g., Run `#34` `51591942311`, Run `#36` `51602955973`) verify **only** the commits they executed against — they do **NOT** verify later local commits (`B6`–`B9`). A documentation statement is never a live operational test.

---

## 1. Repository Preflight Summary (`2026-12-25`)

- **Branch / HEAD / Remote:** `main` at `3cabd51d904d35b815e791650b5c11bd99cfa79f` (`0` ahead, `0` behind `origin/main`).
- **Working tree:** Clean prior to B9 edits.
- **Direct code checks confirmed during B9 preflight:**
  - `pillow==13.0.0` SHA-256 hash-pinned in `services/api/requirements.lock`, `services/cropvision/requirements.lock`, `ml/requirements-train.lock` (absent from `infrastructure/docker/requirements-geo.lock`).
  - `docker-compose.yml` pins `postgis/postgis:16-3.4`, `redis:7.4.12-alpine` with `["redis-server", "--save", "", "--appendonly", "no"]`, and `minio/minio:latest` + `minio/mc:latest` (previously returned HTTP `404`).
  - `services/api/app/db/models/*.py` defines **42** ORM tables; confirmed zero `consent_records` table and zero `complaints` table; `auth.py` has no age-gate; `users.py` has no post-revocation deletion-status polling endpoint.
  - `docs/phase19/OWNER_DECISION_REGISTER.md` holds **16** `**Approval status:** PENDING_OWNER_DECISION` lines (`0` approved).

---

## 2. Source-of-Truth Evidence Matrix

| Claim | Source File / Commit | Evidence Type | Verification Date | Verification Method | Status | Limitation | Decision IDs Affected |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Pillow `13.0.0` pinned in 3 Python locks; zero `PIL.ImageMath` usage; TIFF blocked; `DecompressionBombWarning` promoted | `services/api/requirements.lock`, `services/cropvision/requirements.lock`, `ml/requirements-train.lock`, `media.py`, `quality.py`, `1d4df8c` | `LOCAL_VERIFIED` + `CI_VERIFIED` (historical `#34`/`#36`) | `2026-12-25` | `Select-String` + pytest (`test_pillow_security_controls.py`) + `security_audit.py` | **`CONDITIONALLY_VERIFIED`** | Upstream `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` remains unfixed in released `13.0.0` | `SEC-001`, `PILOT-003` |
| `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` affects `PIL.ImageMath` `DIV_I`/`MOD_I` (`INT32_MIN / -1` `SIGFPE`); PR `#10641` merged unreleased | [PHASE_22_B3_CLOSURE_REPORT.md](./PHASE_22_B3_CLOSURE_REPORT.md), web advisory recheck | `EXTERNAL_DOCUMENTED` | `2026-12-25` | Public advisory / NVD / OpenCVE / PyPI lookup | **`EXTERNAL_DOCUMENTED`** | Local `pip-audit` not installed; relies on CI Run `#34` unwaived visibility + external feeds | `SEC-001` |
| `minio/minio:latest` and `minio/mc:latest` in Compose return HTTP `404` | `docker-compose.yml`, [PHASE_22_B4_MINIO_REPLACEMENT_ASSESSMENT.md](./PHASE_22_B4_MINIO_REPLACEMENT_ASSESSMENT.md) | `EXTERNAL_DOCUMENTED` + `LOCAL_VERIFIED` (Compose inspection) | `2026-12-24` / `2026-12-25` | Registry check (B4) + `Select-String` (B9) | **`LOCAL_VERIFIED`** | Compose intentionally left unmodified pending `INF-001` | `INF-001`, `PILOT-003` |
| `S3ObjectStorageAdapter` supports path+virtual SigV4, `HeadBucket`, multipart, SHA-256 verify, and `redact_presigned_urls()` | `services/api/app/adapters/storage.py`, `logging.py`, `aed2224`, `9bdd946` | `LOCAL_VERIFIED` | `2026-12-24` | Loopback mock S3 pytest suite | **`CONDITIONALLY_VERIFIED`** | **Zero** live cloud provider tests executed (`LIVE_PROVIDER_VERIFIED` = NONE) | `INF-001`, `DR-001`, `DR-003` |
| Cloud object-storage provider pricing & capabilities (R2, S3, B2, RustFS, Garage, AIStor) | [PHASE_22_B4_PROVIDER_COMPARISON.md](./PHASE_22_B4_PROVIDER_COMPARISON.md) | `EXTERNAL_DOCUMENTED` | `2026-12-24` | Official public docs (B4) | **`EXTERNAL_DOCUMENTED`** | Live billing depends on volume/retention (`COST_NOT_VERIFIED`); no Nigerian datacenter in R2/S3/B2 | `INF-001`, `LEG-001` |
| PG 16 encrypted `backup.sh` / `restore.sh` drill passed (`127,536` B, `restore_seconds=1`, `8` GiST indexes) | CI Run `#32` (`51574741109`) & `#34` (`51591942311`) | `CI_VERIFIED` (historical) | `2026-12-25` | Historical GitHub Actions logs | **`CONDITIONALLY_VERIFIED`** | Synthetic 6-row DB only — **cannot** extrapolate to production RTO; local host lacks PG 16 CLI | `DR-001`, `DR-002` |
| `backup.sh` `.meta.json` includes `"encryption_algorithm": "aes-256-cbc-pbkdf2-sha256"` (`off_host_uploaded: false`) | `infrastructure/database/backup.sh`, `094396a` | `LOCAL_VERIFIED` | `2026-12-25` | Unit test (`test_dr_readiness_and_tabletop.py`) | **`LOCAL_VERIFIED`** | Unauthenticated `AES-256-CBC` (AEAD v2 proposed in `ADR_001`); off-host upload not live | `DR-003`, `DR-005`, `INF-001` |
| `least_privilege_roles.sql` excludes PostGIS extension-owned objects (`deptype='e'`) | `infrastructure/database/templates/least_privilege_roles.sql`, `094396a` | `LOCAL_VERIFIED` | `2026-12-25` | Static invariant test | **`NOT_VERIFIED`** (live PG 16) | Never executed against live PG 16 instance | `DR-005`, `PILOT-003` |
| Redis 7.4.12 Compose runs `--save "" --appendonly no`; `AccountDeletionRequest` authoritative in PG | `docker-compose.yml`, `queue.py`, `worker.py`, `b69d74a` | `LOCAL_VERIFIED` | `2026-12-25` | `Select-String` + fake-Redis tests (`test_redis_durability_and_observability.py`) | **`CONDITIONALLY_VERIFIED`** | Live Redis 7 test (`test_redis_worker_reliability.py:177`) skipped locally; no AOF restart drill | `DR-004`, `PILOT-003` |
| Export v2.0 sets `Cache-Control: no-store`; `DELETE /me` survives simultaneous S3 + Redis outage (`202` `PARTIAL_FAILURE`) | `users.py`, `privacy.py`, `17acccb` | `LOCAL_VERIFIED` | `2026-12-25` | `test_privacy_security_and_erasure.py` (synthetic) | **`CONDITIONALLY_VERIFIED`** | Live S3 deletion/version purge, CDN header honoring, and post-revocation status endpoint unverified/missing | `LEG-001`, `LEG-002`, `DR-003` |
| External post-restore erasure replay ledger (`ADR-002`) | [ADR_002_POST_RESTORE_ERASURE_REPLAY.md](./ADR_002_POST_RESTORE_ERASURE_REPLAY.md) | Design only | `2026-12-25` | Direct code audit | **`NOT_IMPLEMENTED`** | Historical backups reintroduce erased users on restore until implemented | `DR-003`, `DR-005`, `LEG-001` |
| Individual `consent_records`, versioned notice acceptance, withdrawal ledger, executed DPAs, age-gate, complaint tracker | `services/api/app/db/models/*.py`, `auth.py`, `users.py` | Direct code audit | `2026-12-25` | `Select-String` across models & routes | **`NOT_IMPLEMENTED`** | `data_access_grants` covers org-to-org sharing only; **zero** legal compliance claimed | `LEG-001`, `LEG-002`, `PILOT-003` |
| ML datasets (`0 B`), trained models (`0`), `CropVision` defaults to `NOT_TRAINED` | `ml/`, `services/cropvision/`, `3cabd51` | `LOCAL_VERIFIED` | `2026-12-25` | Directory listing + `test_ml_pipeline.py` | **`LOCAL_VERIFIED`** | Zero real agricultural photos, zero trained weights, zero field accuracy metrics | `AI-001`, `AI-002`, `AI-003` |
| `weighted_f1`, `balanced_accuracy`, and cross-split exact `content_sha256` leakage check implemented | `ml/evaluation/metrics.py`, `ml/datasets/splitting.py`, `3cabd51` | `LOCAL_VERIFIED` | `2026-12-25` | `test_ml_pipeline.py` (`168 passed, 1 skipped` in B8) | **`CONDITIONALLY_VERIFIED`** | Perceptual near-dup (pHash), temporal split, Wilson/bootstrap CI, OOD dataset, ONNX profile pending | `AI-002`, `AI-003`, `AI-004` |
| Nigerian AEZs & public NARS mandates (IAR, NCRI, IITA) | [NIGERIAN_PILOT_GEOGRAPHY_ASSESSMENT.md](./NIGERIAN_PILOT_GEOGRAPHY_ASSESSMENT.md) | `EXTERNAL_DOCUMENTED` | `2026-12-25` | Web search (mandates only) | **`NOT_VERIFIED`** (site-level) | Zero site visits, zero LGA safety surveys, zero partnerships or endorsements | `AI-004`, `PILOT-001` |
| Remote GitHub Actions CI for commits `B6` (`094396a`), `B7` (`17acccb`), `B8` (`3cabd51`), `B9` | Local Git history | Not executed | `2026-12-25` | `git log` inspection | **`NOT_VERIFIED`** | Prior Run `#34`/`#36` apply strictly to earlier commits | `PILOT-003` |
| Owner approvals across all 16 decisions | [OWNER_DECISION_REGISTER.md](../phase19/OWNER_DECISION_REGISTER.md) | `LOCAL_VERIFIED` | `2026-12-25` | `Select-String` count = `16` `PENDING_OWNER_DECISION` | **`NOT_VERIFIED`** (`0` `OWNER_APPROVED`) | Engineering cannot self-approve any governance gate | All 16 |

---

## 3. Classification Summary

- **`OWNER_APPROVED`:** `0`
- **`LIVE_PROVIDER_VERIFIED`:** `0`
- **`NOT_IMPLEMENTED`:** Consent/DPA/withdrawal/age-gate/complaint tables, post-revocation status endpoint, `ADR-002` erasure replay ledger, ONNX preprocessing profile, near-duplicate pHash, confidence intervals, dataset loader.
- **`CI_VERIFIED` (historical only, not covering `B6`–`B9`):** Run `#32` (`51574741109`), Run `#34` (`51591942311`), Run `#36` (`51602955973`).
