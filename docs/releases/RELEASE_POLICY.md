# Release Policy & Approval Boundaries

**Product:** GEOBAL INTELLIGENCE
**Version:** 0.1.0 (Phase 0 Baseline)
**Last Updated:** 2026-12-22

---

## 1. Versioning Scheme

GEOBAL INTELLIGENCE follows [Semantic Versioning 2.0.0](https://semver.org/):

| Milestone | Example Tag | Meaning |
| --- | --- | --- |
| Foundation & Design | `v0.1.0-alpha.1` | Design system & UX application shells (no backend yet). |
| Core Backend & Auth | `v0.2.0-alpha.1`–`.2` | FastAPI, PostGIS, Redis, Identity & RBAC. |
| Farms & AI Interface | `v0.3.0-alpha.1`–`v0.4.0-alpha.2` | Farm registry, CropVision contract, PlantHealth workflow. |
| Core Engines Beta | `v0.5.0-beta.1`–`v0.9.0-beta.1` | AgroClimate, GeoAgro, PestRisk, CropGrowth, AgroAdvisor, FoodSecurity, Offline PWA. |
| Release Candidate | `v0.9.0-rc.1` | Hardening complete, load/security/restore drills verified. |
| Production v1.0 | `v1.0.0` | Pilot validated, all PRD v1.0 acceptance criteria evidenced, owner approved. |

---

## 2. Git & Commit Governance

- Default branch: `main`.
- Format: Conventional Commits — `<type>(<scope>): <imperative summary>`.
- One logical scope per commit; no unrelated cleanup, debug logs, temporary files, secrets, or raw datasets.
- Never commit directly to force-rewrite shared history.

---

## 3. Strict Human Approval Boundaries

The following actions **strictly require explicit prior approval from the project owner** (silence is never approval):

1. Pushing code to GitHub or any remote repository.
2. Creating public releases or Git tags.
3. Deploying to staging/pilot or production environments.
4. Modifying production infrastructure, DNS, or firewall rules.
5. Running destructive database operations (drops, truncates, irreversible migrations).
6. Purchasing paid services, cloud GPU instances, or commercial data licenses.
7. Activating paid subscriptions.
8. Publishing public-facing communications or legal/privacy statements.
9. Rotating or changing production secrets/credentials.

Every approval request must state: **exact action**, **target environment/repo**, **changes involved**, **risks**, **verification evidence**, and **rollback strategy**.

---

## 4. Release Checklist & Rollback Policy

Before any tagged release:
- All phase quality gates green (lint, typecheck, unit/integration/E2E, migrations, security scans).
- `CHANGELOG.md` updated and aligned with actual git diff.
- No unresolved Critical or High security findings.
- Known limitations, untrained models, and simulated datasets explicitly disclosed in release notes.

**Rollback Policy:**
- Application containers deploy with immutable image tags; rollback reverts traffic to the prior verified tag.
- Database migrations follow expand-and-contract patterns so application rollback does not require destructive down-migrations.
- ML model deployments retain the previous verified ONNX artifact or gracefully degrade to `MODEL_UNAVAILABLE` + human review queue.
