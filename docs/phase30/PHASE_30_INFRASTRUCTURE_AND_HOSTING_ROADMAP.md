# Phase 30 — Infrastructure, Hosting & DR Transition Roadmap

> **PLANNING ONLY — ZERO PROVISIONING, ZERO DOMAIN PURCHASES, ZERO BILLING.**  
> No unverified provider prices, free-tier guarantees, or production capacity estimates are assumed.

---

## 1. Three Planning-Only Infrastructure Scenarios

| Attribute | Scenario 1 — Synthetic Demo | Scenario 2 — Controlled Pilot | Scenario 3 — Production GA |
| --- | --- | --- | --- |
| **Purpose** | Product demos with `is_simulated=true` data only | Limited approved cohort (`PILOT-003` required) | Global/regional multi-tenant production (`v1.0.0` GA) |
| **Frontend (`4` apps)** | Managed static/SSR host | Managed host w/ TLS, WAF, security headers | Multi-region edge/CDN + hardened SSR |
| **Backend API & Worker** | Single isolated container | Separate API + worker containers, non-root, resource limits | Redundant autoscaled services + blue/green deploys |
| **Private CropVision** | Optional (`NOT_TRAINED`) | Strictly private network (`ISO-28`), auth token | Isolated scalable pool behind API only |
| **PostgreSQL 16 + PostGIS 3.4** | Ephemeral/dev instance | Managed single-primary w/ automated encrypted backups | Managed HA multi-AZ + PITR + verified failover (`DR-002`) |
| **Redis 7** | Volatile dev instance | Managed or AOF-persistent (`DR-004`) + PG reconciliation | Managed HA Redis cluster/sentinel + persistence |
| **Object Storage (S3)** | Local filesystem (`dev`) | Contracted S3-compatible provider (e.g., Cloudflare R2 candidate per `INF-001`) + DPA | Redundant cross-region/versioned object storage + lifecycle |
| **Edge / TLS / DNS / Secrets** | Basic HTTPS + dev secrets | Automated TLS, DNS, secret manager, least-privilege IAM | Vault/KMS rotation, WAF/rate-limiting, SIEM, audit trails |
| **Monitoring & Email** | Minimal demo logs | Live metrics/alerts (`DR-005` on-call), verified SMTP/email | Full SLO dashboards, PagerDuty/on-call, transactional email |
| **Backups & DR** | Synthetic resettable | Encrypted off-host backups, `24h` RPO / `4h` RTO *design targets* (`DR-001`) | Multi-GB PITR, cross-region DR drills, proven RPO/RTO |
| **Data Residency / Protection** | Zero real user data | Nigeria/approved residency + NDPA DPA (`LEG-001`/`002`) | Full multi-jurisdiction compliance & DPIA controls |
| **Qualitative Cost Drivers** | Minimal single-node compute | Managed DB, storage, monitoring, TLS, email, expert SLA | HA multi-AZ DB/Redis, GPU (if AI), egress, security audits |
| **Required Authorization** | Demo scope sign-off | All 12 upstream pilot blockers + `PILOT-003` + budget | All 16 blockers + GA sign-off + security/legal approval |

## 2. Conceptual Future Domain Architecture (Illustrative Placeholders Only)

Domain availability and ownership are **NOT** assumed; nothing is registered or configured:
- `www.geobalintelligence.com` — Public product website
- `app.geobalintelligence.com` — GEOBAL FARMER
- `operations.geobalintelligence.com` — GEOBAL OPERATIONS
- `command.geobalintelligence.com` — GEOBAL COMMAND
- `research.geobalintelligence.com` — GEOBAL RESEARCH
- `api.geobalintelligence.com` — Public API gateway (explicitly authorized routes only)

**Strict Non-Exposure Rule:** CropVision (`:8001`), Redis, PostgreSQL/PostGIS, S3 admin panels, and `/metrics` must **never** be exposed publicly merely to match a subdomain layout. **Consolidated Alternative:** fewer subdomains using path-based routing behind a single reverse proxy/CDN to simplify TLS and CORS management during early staging.

## 3. Reliability & DR Transition Gap (Verified CI vs Production)

- **Verified in Ephemeral CI (Run `#68`):** Alembic `0001 -> 0002 -> 0003` (`40->42->43` tables, `8` GiST), 4 query plans (`0.018–0.075ms` on tiny `n=1` synthetic data), encrypted backup manifest `v2.0` (`restore_seconds=1`, HMAC/wrong-key/tamper/unsafe-target all `true`), Redis `7.4.12` `LR-01`–`LR-32`, `DRJ` reconciliation, and controlled graceful AOF restart.
- **Unverified Operational Requirements:** Off-host backup upload/provider, retention/purge execution (`DR-003`/`ADR-002`), production-sized multi-GB restore (`DR-001`/`DR-002`), abrupt power-loss/crash recovery, managed Redis HA, regional failover, on-call staffing (`DR-005`), live alerting sinks, and real-world capacity sizing.
