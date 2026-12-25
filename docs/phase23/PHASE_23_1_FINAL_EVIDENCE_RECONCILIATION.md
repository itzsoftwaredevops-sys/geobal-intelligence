# Phase 23.1 — Final Evidence Reconciliation

**Project:** GEOBAL INTELLIGENCE
**Date:** `2026-12-25`
**Rules:** Zero static audit findings ≠ zero dependency CVEs. Historical CI runs verify **only** the commits they executed against — **NOT** `B6`–`Phase 23.1`.

---

## 1. Historical CI Runs (Documented Repository Evidence)

| Phase | CI Run ID | Scope Verified at That Commit | Covers `B6`–`Phase 23.1` / Current `HEAD`? | Classification |
| --- | --- | --- | --- | --- |
| Phase 21.3.1 | `51574741109` | PG 16 backup/restore drill (`127,536` B, `1s` synthetic DB), 6/6 jobs | **No** | `VERIFIED_HISTORICAL_CI` |
| Phase 22 Track A | `51591942311` | Node 24 actions, Redis 7 `lindex`, PG migrations, unwaived Pillow `pip-audit` | **No** | `VERIFIED_HISTORICAL_CI` |
| Phase 22 Track B3 | `51602955973` | Pillow B3 controls, backend/supply-chain/frontend CI on B3 commit | **No** | `VERIFIED_HISTORICAL_CI` |
| Phase 22 `B6`–`B9` & Phase 23 / `23.1` | *None verified for exact current commit* | Local documentation/tests only | **No** (`NOT_RUN_OR_NOT_VERIFIED`) | `NOT_VERIFIED` |

## 2. Consolidated 8-Class Evidence Matrix

| Evidence Area | Classification | Current Truthful Note |
| --- | --- | --- |
| Local `Ruff` / `MyPy` / `pytest` / `security_audit.py` | `VERIFIED_LOCAL` | See [PHASE_23_1_REGRESSION_VERIFICATION.md](./PHASE_23_1_REGRESSION_VERIFICATION.md) *(fresh Phase 23.1 run recorded there)* |
| `scripts/security_audit.py` (`0` findings) | `VERIFIED_LOCAL` | Checks repo code patterns only — **does NOT clear `pillow==13.0.0` CVE** |
| Pillow `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` | `BLOCKED` / `VERIFIED_HISTORICAL_CI` | Unfixed in released `13.0.0` (last checked `2026-12-25`); `SEC-001` = operational hold, NOT risk acceptance |
| Eight explicit owner planning decisions (`2026-12-25`) | `OWNER_APPROVED` *(conditional planning only)* | Does NOT verify live infrastructure, legal compliance, or model accuracy |
| Cloudflare R2 / AWS S3 / B2 / RustFS live tests | `NOT_VERIFIED` | Zero `VERIFIED_LIVE_EXTERNAL` storage tests executed |
| Redis 7 AOF restart & live queue durability | `NOT_VERIFIED` | Local Redis unavailable; Compose remains `--save "" --appendonly no` |
| Production-scale PG 16 recovery & `ADR-002` replay | `NOT_VERIFIED` | Historical `1s` CI drill is tiny synthetic 6-row DB; `ADR-002` design only |
| Legal compliance / NDPA 2023 / DPAs / consent | `BLOCKED` | Zero counsel review, zero consent table, zero DPAs |
| Agricultural AI datasets, models, expert validation | `NOT_VERIFIED` / `BLOCKED` | `0` datasets, `0` models trained, `0` experts engaged, `0` prod classes |
| Proposed Phase 24 work packages (`A`–`H`) | `PROPOSED` | `PROPOSED_NOT_AUTHORIZED` |
| Controlled pilot & `v1.0.0 GA` | `BLOCKED` | `DENIED` / `NO-GO` |
| Live Windows PG 19 / Docker / paid services | `NOT_APPLICABLE` *(untouched/absent)* | Strictly untouched per boundaries |
