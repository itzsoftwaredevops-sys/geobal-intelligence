# ADR-002: Independent Post-Restore Erasure Replay Ledger

**Status:** `PROPOSED — DESIGN ONLY (NOT IMPLEMENTED, NOT DEPLOYED)`
**Phase:** 22 Track B7 — Section 9
**Date:** `2026-12-25`
**Related Owner Decisions:** `DR-003`, `DR-005`, `INF-001`, `LEG-001`, `LEG-002`

---

## 1. Problem Statement
When PostgreSQL is restored from a historical backup created at time $T_b$, any account erasure completed at time $T_e > T_b$ is rolled back — silently reintroducing erased personal data and reviving active user access if traffic reopens before deletions are re-applied.

## 2. Existing Behavior
`account_deletion_requests` and `audit_logs` reside inside the same PostgreSQL database being restored. There is currently **no external append-only erasure ledger** independent of PostgreSQL backups.

## 3. Candidate Approaches
| Option | Description | Pros | Cons |
| --- | --- | --- | --- |
| **A — External Append-Only Erasure Ledger (Recommended)** | Write minimal SHA-256/HMAC-pseudonymized tombstones (`deletion_request_id`, `subject_user_id_hash`, `completed_at`, `schema_version`) to a separate encrypted append-only bucket/store **outside** the PG snapshot boundary | Survives PG rollback; minimal PII; auditable | Requires approved `INF-001` store & key management (`DR-005`) |
| **B — Separate Micro-Database** | Dedicated independent PostgreSQL instance holding tombstones only | SQL queries & ACID | Extra managed DB cost & ops burden |
| **C — Modify Historical Backups In Place** | Decrypt, delete rows, re-encrypt historical dumps | Removes rows from archives | **Rejected:** breaks immutability/WORM, invalidates checksums, introduces ransomware & corruption risks |
| **D — Operational Manual Log Only** | Operator manually tracks erased UUIDs in vault | Zero code cost | Error-prone, fails at scale |

## 4. Security Implications
- Store **zero** emails, names, phone numbers, GPS coordinates, or raw `object_key`s in the tombstone ledger — only `deletion_request_id`, salted/keyed `user_id` reference (or UUID), and UTC timestamp.
- Protect ledger with append-only / Object Lock (where supported) and separate write credentials from the main runtime API.

## 5. Privacy Implications
- Pseudonymized tombstones themselves carry minimal personal data — counsel (`LEG-001`) must confirm retention duration (`DR-003`) so tombstones expire once all older backups have expired.

## 6. Recovery Implications
- Inserted into Runbook B (`RECOVERY_RUNBOOKS.md`) as a **mandatory traffic gate** between DB restore completion and reopening `/health/ready` / user traffic: replay all tombstones with `completed_at >= backup_timestamp_utc`.

## 7. Retention Implications
- Tombstone retention must be **`>= max_backup_retention_days`** (`DR-003`) so no restorable backup outlives its erasure record.

## 8. Operational Cost
- **`COST_NOT_VERIFIED`** — expected negligible (bytes per deletion) once `INF-001` selects object storage.

## 9. Failure Modes
- **Ledger write fails during deletion:** Do not lose local deletion; mark `tombstone_pending` in PG and retry via worker/sweep.
- **Ledger unreachable during DR restore:** Keep production traffic **gated** until Incident Commander + Security/Privacy Reviewer resolve ledger access.

## 10. Migration Strategy
1. Obtain approvals (`INF-001`, `DR-003`, `DR-005`, `LEG-001`).
2. Provision isolated append-only encrypted store/prefix.
3. Implement tombstone writer + post-restore idempotent replay CLI with dry-run & verification report.
4. Integrate into staging DR restore drill (`DR-EX-11`).

## 11. Test Strategy
Synthetic backup created before `DELETE /me`, tombstone written externally, restore older backup into isolated PG 16 DB, run replay CLI, verify erased user cannot log in and PII/objects remain absent; verify idempotent re-run produces zero errors.

## 12. Owner Decisions Required
- `INF-001` (target storage), `DR-003` (backup & tombstone retention window), `DR-005` (key custody & recovery owner), `LEG-001` / `LEG-002` (legal sufficiency & privacy notice wording).
