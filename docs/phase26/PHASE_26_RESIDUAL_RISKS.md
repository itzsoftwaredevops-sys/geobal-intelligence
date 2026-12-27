# GEOBAL INTELLIGENCE — Phase 26 Residual Risks & Phase 25 Reconciliation

## 1. Phase 25 Baseline Reconciliation

- Final Phase 25 verified commit: `43943b80da1c7939611131d075aed600e853bfd8` (`main`, `0/0` divergence).
- Phase 25 final CI: Run `#59` (`52023260411`), `6/6` jobs `success` (`327 passed, 3 skipped, 1 warning`, `254` static-audit files / `0` findings, `43` tables, `20261226_0003` head, `DR_MANIFEST_VERSION=2.0`, `DR_HMAC_VERIFIED=true`, `LIVE_REDIS_DURABLE_RECONCILIATION_VERIFIED=true`, `LIVE_REDIS_AOF_PERSISTENCE_VERIFIED=true`, `CROPVISION_ISOLATED_ISO_28_VERIFIED=true`, `INFRA_PROXY_CI_VERIFIED=true`).
- Phase 25 residual operational risks remain **OPEN** (zero closed): external storage provider (`external_storage_provider_verified=false`), off-host backup (`external_off_host_backup_verified=false`), production RPO/RTO & WAL/PITR, managed HA Redis failover (CI tested controlled graceful restart only), production VPC/TLS/WAF, capacity sizing, process isolation vs full OS sandbox, CBC+HMAC vs native AEAD (`encryption_authenticated=false`), MinIO Docker Hub HTTP 404 (`INF-001`), and unwaived Pillow `GHSA-rr9w-vmjp-9cg9` (`SEC-001` active).

## 2. Phase 26 AI/ML Residual Risk Register (`RR-ML-01`–`RR-ML-20`)

| ID | Risk | Current Mitigation | Status | Required Future Evidence |
| --- | --- | --- | --- | --- |
| `RR-ML-01` | No validated real-world training dataset | Synthetic-only policy enforced (`OD-ML-02`) | `OPEN` | Authorized licensed dataset (`AI-002`) |
| `RR-ML-02` | Dataset licensing & provenance approval pending | Manifest rejects unverified/missing provenance | `OPEN` | Legal/license clearance (`LEG-001`/`AI-002`) |
| `RR-ML-03` | Participant consent & privacy approval pending | Real participant data blocked (`allow_real_data=False`) | `OPEN` | NDPR/consent review (`LEG-001`/`LEG-002`) |
| `RR-ML-04` | Qualified agronomic taxonomy validation pending | All classes locked `PROPOSED_RESEARCH` | `OPEN` | Plant pathologist review (`AI-001`) |
| `RR-ML-05` | Expert annotation & adjudication pending | Schema & synthetic kappa only | `OPEN` | Qualified dual-annotator campaign |
| `RR-ML-06` | Real geo/temporal leakage assessment pending | Group isolation checks verified synthetically | `OPEN` | Real dataset audit + perceptual hashing |
| `RR-ML-07` | Real-world classification accuracy unverified | Metrics tagged `SYNTHETIC_METRIC_ONLY` | `OPEN` | Held-out field test (`AI-003`) |
| `RR-ML-08` | Real-world calibration unverified | Temperature scaling blocks `independent_test` | `OPEN` | Calibrated val-set evaluation |
| `RR-ML-09` | Real-world OOD rejection performance unverified | Explicit OOD limitation note emitted | `OPEN` | External OOD benchmark (`AI-003`) |
| `RR-ML-10` | Regional & device robustness unverified | Synthetic blur/light/format matrix only | `OPEN` | Multi-region/device field eval |
| `RR-ML-11` | Real-world subgroup fairness unverified | `INSUFFICIENT_SAMPLES` flags enforced | `OPEN` | Stratified subgroup audit |
| `RR-ML-12` | Production artifact signing / PKI trust missing | SHA-256 + optional HMAC only | `OPEN` | Asymmetric signing & KMS trust |
| `RR-ML-13` | Runtime/export portability gaps | CI tests CPU ONNX parity; GPU/edge untested | `OPEN` | Target hardware validation |
| `RR-ML-14` | Production CPU/memory/throughput limits unvalidated | Bounded synthetic CPU benchmark only | `OPEN` | Real load test on staging infra |
| `RR-ML-15` | Scientific promotion approval pending | 20-criterion fail-closed gate active | `OPEN` | Expert + governance + owner sign-off |
| `RR-ML-16` | CropVision production model remains `NOT_TRAINED` | Default backend preserved | `OPEN` | Completed `AI-001`–`AI-004` |
| `RR-ML-17` | `SEC-001` operational hold remains `ACTIVE` | Blocks promotion (`GOV-07`) | `OPEN` | Upstream Pillow fix / formal review |
| `RR-ML-18` | Dependency audit coverage limitations | 4/4 unwaived audits preserved in CI | `OPEN` | Ongoing supply-chain monitoring |
| `RR-ML-19` | Field-trial & shadow-mode validation not executed | Pilot blocked (`PILOT-001`–`003`) | `OPEN` | Authorized controlled pilot |
| `RR-ML-20` | Production monitoring & infra remain unverified | Drift/rollback contracts only | `OPEN` | Live observability deployment |

## 3. Governance State Preserved

- Operational blockers open: **`16/16`** (`0` closed)
- `SEC-001` hold: **`ACTIVE`**
- `CROPVISION_PRODUCTION_MODEL_STATUS`: **`NOT_TRAINED`**
- `CONTROLLED_PILOT`: **`BLOCKED`** (`DENIED`)
- `PRODUCTION_GA`: **`NO_GO`**
- `v1_0_0_release_eligible`: **`false`**
