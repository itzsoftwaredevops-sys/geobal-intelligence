# GEOBAL INTELLIGENCE — Owner Decision Summary (Phase 19)

**Baseline:** `aa2f0b3` (`main`, CI Run [51302817337](https://github.com/itzsoftwaredevops-sys/geobal-intelligence/actions/runs/51302817337) — `3/3 SUCCESS`)
**Controlled Pilot Status:** **BLOCKED / NOT AUTHORIZED** (`0/17` hard gates `PASS`)
**`v1.0.0 GA` Status:** **NO-GO**
**Full Register:** [OWNER_DECISION_REGISTER.md](./OWNER_DECISION_REGISTER.md)

---

## 1. What Has Already Been Verified

- **Codebase & CI (`aa2f0b3`, Run `51302817337`):** Backend (`Ruff`, `MyPy`, `82` pytest, static security audit, live PostGIS 16-3.4 upgrade/downgrade/re-upgrade), Supply-Chain Security (4 SHA-256 hash-pinned Python 3.12 Linux lockfiles, `ML_CPU_SMOKE_OK` CPU-only check, Hadolint, 3 digest-pinned multi-stage Docker builds, Trivy `v0.77.0` scans, CycloneDX SBOMs), and Frontend (`pnpm@12.30.1` frozen lockfile, `0` prod/dev JS advisories, typecheck, lint, `18` Vitest tests, all 4 Next.js builds).
- **Security Controls:** Pure-Python SigV4 S3 adapter, strict JPEG/PNG/WebP allowlist with TIFF rejection prior to Pillow decode, `PY_PIL_IMAGEMATH` static guard, org-scoped RBAC with `404` cross-org isolation, non-root UID `10001` read-only containers.
- **Honest AI State:** `CropVision` is explicitly `NOT_TRAINED`; ML CPU runtime smoke tests confirm runtime packaging only — **no trained model or field accuracy exists**.

## 2. Decisions Awaiting Owner Approval (`0` Approved / `16` Pending)

| ID | Topic | Recommended Option | Approx. Cost Note* | Key Risk | Pilot? | GA? |
| --- | --- | --- | --- | --- | --- | --- |
| `SEC-001` | Pillow `13.0.0` (`GHSA-rr9w-vmjp-9cg9`) | Time-bounded risk acceptance (90d expiry, 30d review) | \$0 | Unpatched upstream decoder lib remains | **Yes** | Yes |
| `INF-001` | Object storage provider | **Cloudflare R2** (pilot); **AWS S3** (enterprise alt.) | Low at pilot scale; live quote req. | Vendor lock-in / residency check | **Yes** | Yes |
| `DR-001` | Pilot RPO / RTO | **RPO ≤ 24h / RTO ≤ 4h** | Low (daily dump + archive) | Up to 24h data loss window | **Yes** | Yes |
| `DR-002` | Production RPO / RTO | **RPO ≤ 15m / RTO ≤ 1h** | Higher (managed PG + WAL/PITR); quote req. | Cost vs downtime tolerance | No | **Yes** |
| `DR-003` | Backup retention | **30d** pilot; **90d daily + 12m monthly** prod | Scales with GB stored; quote req. | PII retention vs NDPA/GDPR | **Yes** | Yes |
| `DR-004` | Redis durability | **AOF `everysec` + DB outbox** (GA); AOF min (pilot) | Modest disk/tier + dev time | Current Compose disables persistence | **Yes** | Yes |
| `DR-005` | Recovery ownership | Named Primary + Secondary + Incident Commander | \$0 internal / quote if contracted | Single point of failure if unnamed | **Yes** | Yes |
| `AI-001` | Crop/disease scope | Human-in-the-loop pilot (`NOT_TRAINED`) first | \$0 | Over-promising AI causes harm | **Yes** | Yes |
| `AI-002` | Dataset licensing & budget | Defer purchase; plan consented collection after legal | Quote/budget cap required | Non-commercial license risk | AI track | **Yes** |
| `AI-003` | GPU training budget | Defer until cleared dataset exists | Live cloud GPU quote required | Unproductive spend without data | AI track | **Yes** |
| `AI-004` | Agronomic validation | Certified agronomist (pilot) + NARS (GA) | Honoraria/MoU quote required | Unvalidated advice harms crops | **Yes** | Yes |
| `LEG-001` | NDPA 2023 & GDPR review | Retain privacy counsel + DPIA | Live law-firm quote required | Regulatory non-compliance | **Yes** | Yes |
| `LEG-002` | Consent forms & DPAs | Multilingual consent + cooperative/vendor DPAs | Bundled/translation quote req. | Illegal PII/image collection | **Yes** | Yes |
| `PILOT-001` | Geography & partner | 1 Nigerian state/LGA + 1 vetted cooperative MoU | Field logistics scoped later | Too broad increases pilot risk | **Yes** | Yes |
| `PILOT-002` | Participant limits | ≤ 50 farmers, ≤ 5 ext., ≤ 2 agronomists, ≤ 100 fields | Caps hosting & review hours | Unbounded queue/cost overrun | **Yes** | Yes |
| `PILOT-003` | Pilot deployment Go/No-Go | **HOLD** until all 17 hard gates are `PASS` | Activates live pilot spend | Launching with unclosed blockers | **Yes** | Yes |

\* *All cost notes are directional planning assumptions only — **no binding quotations have been obtained**. Any pricing not explicitly documented requires a live provider quotation.*

## 3. Recommended Decision Sequence

1. **Immediate (Zero Spend / Unblocks Prep):** `SEC-001`, `DR-001`, `DR-003`, `DR-004`, `DR-005`, `AI-001`, `PILOT-002`.
2. **Infrastructure Selection:** `INF-001` (replaces broken Docker Hub MinIO `404` reference).
3. **External Counsel & Experts:** `LEG-001`, `LEG-002`, `AI-004`, `PILOT-001`.
4. **Post-Pilot / AI & GA Track:** `DR-002`, `AI-002`, `AI-003`.
5. **Final Gate:** `PILOT-003` (only after all 17 gates in [PILOT_AUTHORIZATION_MATRIX.md](./PILOT_AUTHORIZATION_MATRIX.md) pass).

## 4. What Can Proceed With Zero Spend Right Now

Engineering prep documented in [PHASE_19_ENGINEERING_AUDIT.md](./PHASE_19_ENGINEERING_AUDIT.md) (no deployment, no cloud spend, no external contact):
- Optional `S3_ADDRESSING_STYLE` toggle in `storage.py` (prepares for AWS S3 or R2).
- `worker.py` `SIGTERM` graceful shutdown handler + DLQ depth metric / replay CLI.
- Backup dump encryption + off-host upload hook in `backup.sh`.
- Full data-portability export & `CropImage` blob cleanup inside `DELETE /api/v1/users/me`.
- Server-side `Idempotency-Key` deduplication store matching `syncEngine.ts`.
- Standardizing `409` conflict JSON schema and CI OpenAPI breaking-change check.

## 5. What Requires Infrastructure (Not Yet Provisioned)

- Live staging PostgreSQL/PostGIS backup & restore drill (Gate 5).
- Live Redis AOF restart, pending-job reconciliation, and DLQ recovery tests (Gate 7).
- Live S3-compatible bucket integration tests (Gate 3).
- Live staging load test sized to `PILOT-002` caps (Gate 8).
- Live Open-Meteo & Copernicus external provider smoke tests (Gate 10).
- Remote cloud GPU training once `AI-002`/`AI-003` clear.

## 6. What Requires External Partners (No Outreach Performed Yet)

- **Privacy Counsel:** NDPA 2023 / GDPR review, DPIA, multilingual consent & DPA templates (`LEG-001`, `LEG-002`).
- **Agronomists / NARS:** Validation of proposed Maize/Rice/Sorghum classes & advisory rules (`AI-004`).
- **Cooperative Partner:** Signed MoU, geography confirmation, farmer onboarding (`PILOT-001`).
- **Physical-Device Field Testers:** Android Chrome `360×740` offline/2G/3G QA (Gate 9).
