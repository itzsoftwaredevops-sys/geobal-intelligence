# Phase 22 Track B6 — Backup Retention & Lifecycle Governance Assessment

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B6
**Date:** `2026-12-25`
**Decision Status:** `DR-003` = **`OWNER DECISION REQUIRED`** *(No retention durations approved, no backups deleted, no provider lifecycle rules created.)*

---

## 1. Retention Decision Matrix (15 Dimensions)

| # | Policy Dimension | Current Implementation | Existing Evidence | Missing Evidence | Operational / Legal Risk | Required Owner Decision |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Backup frequency | Manual script (`backup.sh`) | CI drill runs on push | No automated prod cron/scheduler | Excessive data-loss window | `DR-001`, `DR-002` |
| 2 | Retention duration | Pure-Python evaluator only (`select_expired_backups`) | Unit-tested boundary logic (B4) | No approved numeric window | Over-retention (privacy/cost) or under-retention | `DR-003` |
| 3 | Daily/weekly/monthly classes | Not implemented | Proposed in Phase 18/19 docs | No GFS tiering automation | High storage cost or shallow history | `DR-003` |
| 4 | Encryption-key retention | External key file/passphrase | ADR-001 recommends KMS/envelope DEK | No key-retention schedule | **Unrecoverable historical backups** if key deleted early | `DR-005`, `DR-003` |
| 5 | Backup expiration | `prune_expired_backups()` helper | Mocked deletion failure test (B4) | No live bucket lifecycle rule | Unbounded growth & PII persistence | `DR-003`, `INF-001` |
| 6 | Legal holds | Not implemented | None | No hold flag/procedure | Accidental deletion during dispute/audit | `LEG-001`, `DR-003` |
| 7 | Privacy deletion interaction | DB scrub records `"Pending DR-003 backup retention approval"` | `test_dr_readiness_and_tabletop.py` (`DR-EX-11`) | No replay-deletion log post-restore | Erased PII lingers in backups or reappears on restore | `DR-003`, `LEG-001` |
| 8 | Object versioning | Not configured | Provider capability reviewed in B4 | No live bucket | Overwrite/accidental delete irreversible | `INF-001` |
| 9 | Immutable backups / Object Lock | Not configured | AWS S3 & B2 support WORM; R2 limited | No live WORM bucket | Ransomware or credential theft deletes backups | `INF-001`, `DR-003` |
| 10 | Off-host replication | Not implemented (`off_host_uploaded: false`) | 7-state coordinator tested locally | No approved target bucket | Total loss on single-host failure | `INF-001`, `DR-001` |
| 11 | Failed backup cleanup | `backup.sh` cleans `TMP_DIR` on EXIT | Tested in CI drill | No remote orphan cleanup job | Lingering partial/stale artifacts | `INF-001`, `DR-003` |
| 12 | Orphaned objects | Not implemented | Documented in dependency graph | No DB↔S3 reconciler | Wasted cost & missed erasures | `INF-001` |
| 13 | Backup inventory | Local `.meta.json` + `.sha256` | Verified in B6 contract test | No central catalog/registry | Unclear latest recoverable snapshot | `INF-001`, `DR-003` |
| 14 | Restore-test frequency | CI drill on push | CI Runs `#32`, `#34` | No scheduled staging/prod drill cadence | Silent backup rot | `DR-001`, `DR-002` |
| 15 | Audit trail | Local script stdout & `.meta.json` | CI logs | No immutable backup/prune audit sink | Weak incident forensics | `DR-003`, `DR-005` |

## 2. Explicit Governance Tension: Retention vs Privacy Erasure vs Immutability

- **Deleting a primary PostgreSQL record does NOT erase historical backup copies.**
- Immutable/WORM backups protect against ransomware and accidental deletion, **but intentionally prevent early deletion of erased users' historical rows** until the retention window expires.
- Under NDPA 2023 and GDPR, this requires:
  1. Explicit disclosure in privacy notices (`LEG-002`) stating that erased records persist inside encrypted backups until scheduled expiry (`DR-003`).
  2. Strict encryption and access restriction on historical backups (`DR-005`).
  3. A **post-restore erasure replay procedure** (see `RECOVERY_RUNBOOKS.md` Runbook B & `DR-EX-11`) so restoring an older snapshot never silently restores an erased user account into active service.
- **Status:** Legal counsel approval (`LEG-001`) and owner retention selection (`DR-003`) are both **`PENDING_OWNER_DECISION`**.
