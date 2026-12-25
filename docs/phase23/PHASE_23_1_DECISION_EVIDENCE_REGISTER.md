# Phase 23.1 — Decision Evidence Register

**Project:** GEOBAL INTELLIGENCE
**Date:** `2026-12-25`

> **Separation Principle:** Owner-supplied deliberation evidence establishes **strategic intent and authorization boundaries** ONLY — it never substitutes for **technical verification evidence**, **legal opinions**, **expert validation**, or **live operational proof**.

| ID | Owner-Supplied Evidence (`2026-12-25`) | Technical Verification Evidence | Evidence Type Separation |
| --- | --- | --- | --- |
| `LEG-001` | Option B (`APPROVE_WITH_CONDITIONS`, `\$0`) | B7 data inventory & 16-topic matrix | Planning intent ≠ legal compliance / counsel memo (`NOT_VERIFIED`) |
| `INF-001` | Option A (`APPROVE_WITH_CONDITIONS`, `\$0`) | B4/B4.1 SigV4 loopback mock tests; Compose MinIO `404` | Preferred candidate ≠ live S3 compatibility / pricing (`NOT_VERIFIED`) |
| `SEC-001` | Option A (`APPROVE_WITH_CONDITIONS`, `\$0`) | B3 controls, TIFF block, zero `ImageMath`; CI `#34` unwaived `pip-audit` | Operational hold ≠ remediated CVE / risk acceptance (`NOT_AUTHORIZED`) |
| `AI-004` | Option C (`APPROVE_WITH_CONDITIONS`, `\$0`) | B8 5-role framework & draft checklist | Planning intent ≠ engaged experts / endorsement (`0` engaged) |
| `DR-001` | Option B (`APPROVE_WITH_CONDITIONS`, `\$0`, `24h`/`4h`) | Historical CI `#32`/`#34` synthetic `1s` DB restore | Design target ≠ measured pilot/prod RTO (`NOT_VERIFIED`) |
| `DR-004` | Option F (`APPROVE_WITH_CONDITIONS`, `\$0`) | B5 fake-Redis tests; Compose `--save "" --appendonly no` | Hybrid plan ≠ configured AOF / live restart drill (`NOT_VERIFIED`) |
| `DR-005` | Option A (`APPROVE_WITH_CONDITIONS`, `\$0`) | B6 runbooks + `least_privilege_roles.sql` static check | Role model ≠ named humans / 24/7 coverage (`NOT_VERIFIED`) |
| `AI-001` | Option C (`APPROVE_WITH_CONDITIONS`, `\$0`) | B8 scope assessment; `0` datasets, `0` models (`NOT_TRAINED`) | Research direction ≠ trained model / prod classes (`0`) |
| `DR-003` | *None (`PENDING_OWNER_DECISION`)* | B6 retention assessment + `ADR-002` design | Blocked by external `LEG-001` legal memo |
| `LEG-002` | *None (`PENDING_OWNER_DECISION`)* | B7 audit: no `consent_records` / DPAs / age-gate / complaints | Blocked by external `LEG-001` drafting |
| `DR-002` | *None (`PENDING_OWNER_DECISION`)* | No WAL/PITR or multi-AZ evidence | Blocked by live staging evidence |
| `PILOT-001` | *None (`PENDING_OWNER_DECISION`)* | B8 3-corridor public desk matrix only | Blocked by live LGA safety/connectivity/coop survey |
| `AI-002` | *None (`PENDING_OWNER_DECISION`)* | `0 B` datasets; B8 12-item checklist | Blocked by upstream dependencies |
| `AI-003` | *None (`PENDING_OWNER_DECISION`)* | CPU lock smoke (historical CI); no CUDA locally | Blocked by upstream `AI-002` dataset |
| `PILOT-002` | *None (`PENDING_OWNER_DECISION`)* | B9 illustrative capacity scenarios | Blocked by upstream `PILOT-001`/`AI-004` |
| `PILOT-003` | *None (`PENDING_OWNER_DECISION`)* | `17/17` hard gates open (`DENIED`) | Blocked by all 12 upstream pilot blockers |
