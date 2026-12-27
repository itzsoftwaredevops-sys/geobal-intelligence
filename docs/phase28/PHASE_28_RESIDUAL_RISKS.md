# GEOBAL INTELLIGENCE — Phase 28 Residual Risk Register (`RR-INT-01`–`RR-INT-24`)

Preserves all Phase 25, Phase 26 (`RR-ML-01`–`RR-ML-20`), and Phase 27 (`RR-PROD-01`–`RR-PROD-23`) residual risks. Zero operational risks are closed or accepted under Phase 28.

| ID | Description | Status | Approval Category |
| --- | --- | --- | --- |
| `RR-INT-01` | Real production cross-service integration unverified | `OPEN` | Infrastructure / Ops |
| `RR-INT-02` | External storage provider unverified | `OPEN` | `INF-001` |
| `RR-INT-03` | External off-host backup unverified | `OPEN` | `DR-001`/`DR-005` |
| `RR-INT-04` | Production RPO/RTO unvalidated | `OPEN` | `DR-001`–`DR-005` |
| `RR-INT-05` | Production PostgreSQL HA/PITR unverified | `OPEN` | `INF-001`/`DR-002` |
| `RR-INT-06` | Managed Redis HA and abrupt-crash durability unverified | `OPEN` | `INF-001`/`DR-004` |
| `RR-INT-07` | Production network isolation unverified | `OPEN` | `INF-001`/`SEC-001` |
| `RR-INT-08` | Production CPU, memory, and concurrency capacity unvalidated | `OPEN` | Infrastructure / Perf |
| `RR-INT-09` | Synthetic benchmarks do not establish production capacity | `OPEN` | Infrastructure / Perf |
| `RR-INT-10` | Real-user browser & usability behavior unverified | `OPEN` | `PILOT-001`–`PILOT-003` |
| `RR-INT-11` | Formal WCAG 2.1 AA conformance unverified | `OPEN` | Accessibility Review |
| `RR-INT-12` | Native linguistic review (`ha`/`yo`/`ig`/`fr`) pending | `OPEN` | Localization Review |
| `RR-INT-13` | External weather, satellite, and geospatial providers inactive | `OPEN` | `LEG-001` / Provider |
| `RR-INT-14` | Actual external notification delivery unverified | `OPEN` | Infrastructure / Ops |
| `RR-INT-15` | Full cross-device offline sync limitations remain | `OPEN` | Product Engineering |
| `RR-INT-16` | Actual farmer participation unauthorized | `OPEN` | `PILOT-003` (`DENIED`) |
| `RR-INT-17` | Real-world model accuracy unverified | `OPEN` | `AI-001`–`AI-004` |
| `RR-INT-18` | Real-world calibration & robustness unverified | `OPEN` | `AI-001`–`AI-004` |
| `RR-INT-19` | Production model remains `NOT_TRAINED` | `OPEN` | `AI-001`–`AI-004` |
| `RR-INT-20` | Scientific validation & expert approval pending | `OPEN` | `AI-001`–`AI-004` |
| `RR-INT-21` | Dependency advisory & audit coverage limitations remain | `OPEN` | `SEC-001` |
| `RR-INT-22` | `SEC-001` operational hold remains `ACTIVE` | `OPEN` | `SEC-001` |
| `RR-INT-23` | Controlled pilot remains `BLOCKED` (`DENIED`) | `OPEN` | `PILOT-001`–`PILOT-003` |
| `RR-INT-24` | Production release & deployment approval pending | `OPEN` | Owner Release Gate |
