# Phase 29 — Consolidated Residual Risks

All residual risks carried into the Phase 30 owner decision gate are listed below with honest severity and current disposition. **Zero risks have been waived or accepted by Phase 29.**

---

| Risk ID | Severity | Domain | Description | Linked Blocker(s) | Disposition |
| --- | --- | --- | --- | --- | --- |
| `RR-29-01` | **High** | Supply Chain | Upstream-unfixed Python advisories (including Pillow `13.0.0` `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` and `3/4` lockfiles returning non-zero audit exits). | `SEC-001` | **OPEN — Hold ACTIVE** |
| `RR-29-02` | **High** | Scientific / ML | CropVision production model is **`NOT_TRAINED`**; zero real-world datasets licensed or evaluated; heuristic risk/food-security models uncalibrated. | `AI-001`–`AI-004` | **OPEN — Honest Default Enforced** |
| `RR-29-03` | **High** | Infrastructure | No live staging/production cluster, managed PostgreSQL/PostGIS/Redis, TLS/WAF, or contracted S3-compatible storage (MinIO community image tag HTTP 404). | `INF-001` | **OPEN** |
| `RR-29-04` | **High** | Disaster Recovery | Off-host encrypted backups, retention/purge schedules, multi-GB RTO/RPO drills, and incident response ownership are unverified outside tiny ephemeral CI runners. | `DR-001`–`DR-005` | **OPEN** |
| `RR-29-05` | **High** | Legal & Privacy | Formal NDPA/GDPR compliance opinion, data-processing agreements, consent forms, third-party API terms (Open-Meteo/Copernicus/WaPOR), and SBOM license review pending counsel. | `LEG-001`, `LEG-002` | **OPEN** |
| `RR-29-06` | **High** | Product / Pilot | No physical Android/iOS field trials, low-bandwidth rural network testing, native `ha`/`yo`/`ig`/`fr` review, or manual screen-reader/WCAG audit completed. | `PILOT-001`–`PILOT-003` | **OPEN — Pilot DENIED** |
| `RR-29-07` | **Medium** | E2E Testing | `BROWSER-13` verifies client-side validation/compression/queueing only; browser suite uses synthetic loopback API mock rather than live stacked API + PostGIS + Redis + S3. | `INF-001`, `PILOT-001` | **Disclosed Limitation** |
| `RR-29-08` | **Medium** | Security Assurance | No external penetration test, DAST assessment, production secret-management rotation drill, or runtime container egress policy verification completed. | `SEC-001`, `INF-001` | **OPEN** |
| `RR-29-09` | **Medium** | Capacity & Cost | Synthetic in-process benchmark (`420/420`) does not prove concurrent real-world throughput; zero cloud cost modeling or billing verification exists (`USD 0.00` spent). | `INF-001`, `DR-002` | **OPEN** |
| `RR-29-10` | **Low** | Local Environment | Local Windows dev host runs Python `3.14.5` (vs target containerized Python `3.12`) with constrained RAM (`~392 MiB` free) and disk (`~2.83 GiB` free); local `pnpm build` skipped in favor of CI `4/4` builds. | None (dev-host note) | **Mitigated by Linux CI** |
