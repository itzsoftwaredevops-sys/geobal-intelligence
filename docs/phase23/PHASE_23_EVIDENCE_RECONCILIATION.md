# Phase 23 — Evidence Reconciliation Matrix

**Project:** GEOBAL INTELLIGENCE
**Phase:** 23 — Preparation Stage
**Date:** `2026-12-25`
**Baseline SHA:** `a0113a29bcd9c0d28a23ba27ddc99eecae97f65b` (`a0113a2`)

> **Rule:** Historical CI runs (`#32` `51574741109`, `#34` `51591942311`, `#36` `51602955973`) verify **only** the earlier commits they ran against — they do **NOT** verify commits `B6` (`094396a`), `B7` (`17acccb`), `B8` (`3cabd51`), `B9` (`a0113a2`), or Phase 23.

---

## Consolidated Evidence Matrix

| Evidence Item | Commit / Source | Classification | Date | Limitations | Affected Decisions |
| --- | --- | --- | --- | --- | --- |
| 16 owner decisions all `PENDING_OWNER_DECISION` | [OWNER_DECISION_REGISTER.md](../phase19/OWNER_DECISION_REGISTER.md) | `VERIFIED_LOCAL` | `2026-12-25` | `0` approved; engineering cannot self-approve | All 16 |
| Pillow `13.0.0` pinned in 3 locks; TIFF blocked; `0` `PIL.ImageMath`; bomb warning raised | `1d4df8c`, [PHASE_22_B3_CLOSURE_REPORT.md](../phase22/PHASE_22_B3_CLOSURE_REPORT.md) | `CONDITIONALLY_VERIFIED` | `2026-12-24` / `2026-12-25` | `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` remains unfixed upstream; local `pip-audit` unavailable | `SEC-001`, `PILOT-003` |
| `minio/minio:latest` & `minio/mc:latest` HTTP `404` in `docker-compose.yml` | `docker-compose.yml`, [PHASE_22_B4_MINIO_REPLACEMENT_ASSESSMENT.md](../phase22/PHASE_22_B4_MINIO_REPLACEMENT_ASSESSMENT.md) | `VERIFIED_LOCAL` (Compose) / `NOT_VERIFIED` (live alt) | `2026-12-24` | Compose left unchanged pending `INF-001` | `INF-001`, `PILOT-003` |
| `S3ObjectStorageAdapter` SigV4, `HeadBucket`, multipart, `redact_presigned_urls()` | `aed2224`, `9bdd946`, [PHASE_22_B4_1_CLOSURE_REPORT.md](../phase22/PHASE_22_B4_1_CLOSURE_REPORT.md) | `CONDITIONALLY_VERIFIED` | `2026-12-24` | **Zero** `VERIFIED_LIVE_EXTERNAL` cloud provider tests executed | `INF-001`, `DR-001`, `DR-003` |
| PG 16 encrypted `backup.sh` / `restore.sh` drill (`127,536` B, `1s` restore, `8` GiST) | CI Runs `#32` (`51574741109`) & `#34` (`51591942311`) | `VERIFIED_CI` (historical) | `2026-12-25` | Synthetic 6-row DB only — **cannot** extrapolate to production RTO; local PG 16 CLI absent | `DR-001`, `DR-002` |
| `backup.sh` `.meta.json` `"encryption_algorithm"` fix (`off_host_uploaded: false`) | `094396a`, [PHASE_22_B6_CLOSURE_REPORT.md](../phase22/PHASE_22_B6_CLOSURE_REPORT.md), [ADR_001](../phase22/ADR_001_BACKUP_AUTHENTICATED_ENCRYPTION.md) | `VERIFIED_LOCAL` | `2026-12-25` | Unauthenticated `AES-256-CBC` (AEAD v2 proposed); live off-host upload absent | `DR-003`, `DR-005`, `INF-001` |
| `least_privilege_roles.sql` PostGIS exclusion invariants | `094396a`, `infrastructure/database/templates/least_privilege_roles.sql` | `NOT_VERIFIED` (live PG 16) | `2026-12-25` | Static invariant check passed; never executed against live PG 16 | `DR-005`, `PILOT-003` |
| Redis `7.4.12-alpine` Compose `--save "" --appendonly no`; `BLMOVE`/DLQ + PG deletion authority | `b69d74a`, [PHASE_22_B5_CLOSURE_REPORT.md](../phase22/PHASE_22_B5_CLOSURE_REPORT.md) | `CONDITIONALLY_VERIFIED` | `2026-12-25` | Live Redis 7 test (`test_redis_worker_reliability.py:177`) skipped locally; no AOF restart drill | `DR-004`, `PILOT-003` |
| Export v2.0 `Cache-Control: no-store`; `DELETE /me` survives S3+Redis outage (`202`) | `17acccb`, [PHASE_22_B7_CLOSURE_REPORT.md](../phase22/PHASE_22_B7_CLOSURE_REPORT.md) | `CONDITIONALLY_VERIFIED` | `2026-12-25` | Live S3 version purge, CDN header honoring, and post-revocation status endpoint missing | `LEG-001`, `LEG-002`, `DR-003` |
| External post-restore erasure replay ledger (`ADR-002`) | [ADR_002](../phase22/ADR_002_POST_RESTORE_ERASURE_REPLAY.md) | `NOT_IMPLEMENTED` | `2026-12-25` | Design only; historical dumps revive erased accounts upon restore | `DR-003`, `DR-005`, `LEG-001` |
| Individual `consent_records`, withdrawal ledger, DPAs, age-gate, complaint tracker | `services/api/app/db/models/*.py`, `auth.py`, `users.py` | `NOT_IMPLEMENTED` | `2026-12-25` | `data_access_grants` is org-to-org only; zero legal compliance claimed | `LEG-001`, `LEG-002`, `PILOT-003` |
| Datasets (`0 B`), trained models (`0`), `CropVision = NOT_TRAINED` | `3cabd51`, [PHASE_22_B8_CLOSURE_REPORT.md](../phase22/PHASE_22_B8_CLOSURE_REPORT.md) | `VERIFIED_LOCAL` | `2026-12-25` | Zero real photos, zero trained weights, zero field accuracy metrics | `AI-001`, `AI-002`, `AI-003` |
| `weighted_f1`, `balanced_accuracy`, cross-split `content_sha256` leakage check | `3cabd51`, `ml/evaluation/metrics.py`, `ml/datasets/splitting.py` | `CONDITIONALLY_VERIFIED` | `2026-12-25` | pHash near-dup, temporal split, Wilson/bootstrap CI, OOD suite, ONNX profile pending | `AI-002`, `AI-003`, `AI-004` |
| Nigerian agroecological corridors & NARS mandates (IAR, NCRI, IITA) | [NIGERIAN_PILOT_GEOGRAPHY_ASSESSMENT.md](../phase22/NIGERIAN_PILOT_GEOGRAPHY_ASSESSMENT.md) | `NOT_VERIFIED` (site-level) | `2026-12-25` | Public mandate references only; zero site visits, zero LGA safety surveys, zero partnerships | `AI-004`, `PILOT-001` |
| Phase 22 Track B9 owner readiness packages | `a0113a2`, [PHASE_22_B9_CLOSURE_REPORT.md](../phase22/PHASE_22_B9_CLOSURE_REPORT.md) | `VERIFIED_LOCAL` | `2026-12-25` | Documentation only; does not grant approval or remote CI evidence | All 16 |
| Security risk register baseline | [RISK_REGISTER.md](../security/RISK_REGISTER.md) | `VERIFIED_LOCAL` | `2026-12-25` | Historical baseline — see Phase 22 B3–B9 for current mitigation updates | `SEC-001`, `INF-001`, `DR-*` |
| Remote GitHub Actions CI for `B6`, `B7`, `B8`, `B9`, Phase 23 | Git history / no remote push authorized | `NOT_VERIFIED` | `2026-12-25` | Remote CI status cannot be assumed from local `origin/main` tracking ref | `PILOT-003` |
| Physical Android Chrome PWA QA (`360×740`, 2G/3G) | [PILOT_AUTHORIZATION_MATRIX.md](../phase19/PILOT_AUTHORIZATION_MATRIX.md) Gate 9 | `NOT_VERIFIED` | `2026-12-25` | Emulation only; zero real hardware field testing | `PILOT-003` |
| Controlled Pilot (`PILOT-003`) & `v1.0.0 GA` | [V1_GO_NO_GO_CHECKLIST.md](../releases/V1_GO_NO_GO_CHECKLIST.md) | **`BLOCKED`** | `2026-12-25` | `16/16` owner decisions pending; `17/17` hard gates open | `PILOT-003`, GA |

---

## Reconciliation Totals

- **`VERIFIED_LIVE_EXTERNAL`:** `0`
- **`OWNER_APPROVED`:** `0`
- **`NOT_APPLICABLE`:** `0`
- **All detailed source packages:** linked under [docs/phase22/](../phase22/PHASE_22_B9_OWNER_DECISION_DASHBOARD.md) and [docs/phase19/](../phase19/OWNER_DECISION_REGISTER.md).
