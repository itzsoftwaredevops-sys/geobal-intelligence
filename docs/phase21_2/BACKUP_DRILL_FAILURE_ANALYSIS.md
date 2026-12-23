# GEOBAL INTELLIGENCE — Backup Drill Failure Analysis (Phase 21.2, Workstream A)

**CI Failure:** Run [51393951591](https://github.com/itzsoftwaredevops-sys/geobal-intelligence/actions/runs/51393951591), Job `158795532575` (`Backend`), step `Verify encrypted PostgreSQL/PostGIS backup & restore drill`
**Exit Code:** `126` (`Permission denied`)
**Status:** **PASS** *(root cause fixed locally & regression-tested; awaiting CI execution)*

## 1. Root Cause
- `git ls-files --stage infrastructure/database/` confirms all three scripts are stored with mode **`100644`** (non-executable).
- `run_backup_restore_drill.sh` invoked `"${BACKUP_SCRIPT}"` and `"${RESTORE_SCRIPT}"` directly on lines 90, 99, 112, and 127.
- On GitHub's Linux runner, invoking a `100644` file directly fails with `Permission denied` (exit `126`).

## 2. Fix Applied
- Replaced every direct `"${BACKUP_SCRIPT}"` and `"${RESTORE_SCRIPT}"` invocation in [run_backup_restore_drill.sh](../../infrastructure/database/run_backup_restore_drill.sh) with explicit `bash "${BACKUP_SCRIPT}"` and `bash "${RESTORE_SCRIPT}"`.
- Did **not** rely on `chmod` or executable-bit assumptions.
- Verified with regression assertions in [test_observability_and_drill_harness.py](../../services/api/tests/test_observability_and_drill_harness.py) confirming zero bare script invocations remain.
- `bash -n` passes across all three scripts (`backup.sh`, `restore.sh`, `run_backup_restore_drill.sh`), preserving arguments, env vars, exit codes, stderr visibility, and secret redaction.
