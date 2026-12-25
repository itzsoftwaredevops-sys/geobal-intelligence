# Decision Packages — `AI-001` Through `AI-004`: Scope, Datasets, Compute & Experts

**Authoritative Register:** [OWNER_DECISION_REGISTER.md](../phase19/OWNER_DECISION_REGISTER.md)
**Phase:** 22 Track B9 — Workstream B9.5
**Date:** `2026-12-25`
**Verified Baseline:** **`0` datasets downloaded (`0 B`), `0` trained models, `CropVision = NOT_TRAINED`, `0` experts engaged, `0` real agricultural accuracy metrics.**

---

## Package 1 — `AI-001`: Initial Crop and Disease-Class Scope

1. **Decision statement:** Approve the initial pilot operating mode (`human-in-the-loop`) and candidate crop/disease shortlist to submit for qualified expert confirmation (`AI-004`). **Does NOT approve Maize-only AI scope automatically.**
2. **Current state:** **`PENDING_OWNER_DECISION`** *(Readiness: `READY_FOR_OWNER_REVIEW`)*.
3. **Evidence:** [INITIAL_CROP_AND_DISEASE_SCOPE.md](./INITIAL_CROP_AND_DISEASE_SCOPE.md), [AI_AND_PILOT_OWNER_DECISION_PACKAGES.md](./AI_AND_PILOT_OWNER_DECISION_PACKAGES.md).
4. **Missing evidence:** Zero license-cleared datasets (Group B = `0`), zero expert-labeled field images (Group C = `0`), no NARS taxonomy confirmation.
5. **Options:** (1) Human-in-the-loop pilot first (`0` automated AI classes; `CropVision = NOT_TRAINED`) across Maize, Rice, or Sorghum; (2) Narrow Maize-first AI track *after* consented data + dual labeling; (3) Simultaneous 3-crop AI track (Maize + Rice + Sorghum).
6. **Maturity differentiation:** Research demo ≠ Expert-reviewed classification ≠ Supervised field evaluation ≠ Controlled pilot ≠ Production diagnosis.
7. **Benefits / Risks:** Option 1 prevents false-confidence harm and wasted GPU spend; Option 3 risks severe Sorghum/Rice data scarcity and lookalike/OOD failure.
8. **Costs / resource categories:** Annotation/review effort scales steeply with crop & class count (`COST_NOT_VERIFIED`).
9. **Dependencies:** Upstream for `AI-002`, `AI-003`, `AI-004`, `PILOT-001`.
10. **Reversibility:** High before training begins; medium after dataset collection starts.
11. **Recommended option:** Option 1 for initial controlled-pilot launch, deferring automated ML crop choice until `AI-004` + `AI-002` evidence exists.
12. **Conditions:** Written NARS/agronomist confirmation of class definitions & Group E out-of-scope exclusions before dataset acquisition.
13. **Owner approval field:** `OWNER SIGNATURE / SELECTED OPTION: _______________________ (PENDING / UNSIGNED)`
14. **Decision date field:** `DECISION DATE: PENDING — NOT YET DECIDED`
15. **Decision evidence reference:** [INITIAL_CROP_AND_DISEASE_SCOPE.md](./INITIAL_CROP_AND_DISEASE_SCOPE.md); Status: **`PENDING_OWNER_DECISION`**.

---

## Package 2 — `AI-002`: Dataset Provenance, Licensing & Acquisition Budget

1. **Decision statement:** Approve dataset licensing clearance rules, commercial-use legal gate, storage destination, and acquisition/annotation budget cap.
2. **Current state:** **`PENDING_OWNER_DECISION`** *(Readiness: `BLOCKED_BY_DEPENDENCY` — requires `AI-001`, `AI-004`, `INF-001`, `LEG-001`, `LEG-002`)*.
3. **Evidence:** **`0` datasets downloaded (`0 B`)**; [DATASET_PROVENANCE_AND_LICENSING_ASSESSMENT.md](./DATASET_PROVENANCE_AND_LICENSING_ASSESSMENT.md) (12-item checklist); `ml/datasets/splitting.py` (exact SHA-256 + grouped splits); `train_cropvision.py` (blocks `license_verified=False`).
4. **Missing evidence:** Canonical archive checksums/counts, counsel copyright memo (`PlantDoc` web-scraping risk, `PlantVillage` mirror variance, `CGIAR/IITA/FAO` per-DOI terms), field-collection & annotation quotes.
5. **12-Dimension Source Acceptance Matrix:**

| Source Candidate | License | Copyright | Commercial Use | Redistribution | Attribution | Geo Provenance | Annotation Quality | Taxonomy | Image Rights | Privacy | Versioning | Maintenance |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `PlantVillage` | `PARTIALLY_VERIFIED` (CC BY 4.0 primary) | Verify canonical archive | Counsel check | Mirror-dependent | Required | Mostly NA lab | Research-lab | Check vs `AI-001` | Detached leaves | Low PII | Check tag | Static |
| `PlantDoc` | `PARTIALLY_VERIFIED` (repo CC BY 4.0) | **HIGH RISK** (web-scraped) | **Unverified / risky** | **Risky** | Required | Global web | Student/crowd | Check vs `AI-001` | Third-party risk | Check EXIF/faces | Check commit | Static |
| `CGIAR / IITA / FAO` | Per-DOI (`NOT_VERIFIED`) | Per-DOI | Often `NC` — verify | Per-DOI | Required | SSA / NG possible | Often specialist | Verify per DOI | Verify MTA | Check PII/GPS | Verify DOI | Varies |
| Pilot Field Data | Consent-based (`NOT_COLLECTED`) | `LEG-001`/`LEG-002` | Separate opt-in | Private only | N/A | Approved NG LGA | Dual agronomist | Follows `AI-001` | Explicit consent | EXIF strip | `dataset_versions` | Active |

6. **Options:** (1) Defer bulk acquisition until human-in-the-loop pilot + `LEG-001`/`LEG-002` enable consented NG collection; (2) Fund legal audit of canonical `CC BY 4.0` releases for non-prod benchmarking only; (3) Combined audit + consented collection budget cap.
7. **Benefits / Risks:** Consented NG field data maximizes real-world fidelity and legal clarity; public-only sets suffer severe domain shift and copyright risk.
8. **Costs / resource categories:** Legal license review, field capture logistics, cooperative/farmer support, dual-agronomist annotation stipends, private object storage (`INF-001`), checksum/tooling (`COST_NOT_VERIFIED`).
9. **Dependencies:** **`AI-001`**, **`AI-004`**, **`INF-001`**, **`LEG-001`**, **`LEG-002`**; gates **`AI-003`**.
10. **Reversibility:** High prior to download/spend; low once spent or contractually committed.
11. **Recommended option:** Option 1 (no downloads/purchases until prerequisites close).
12. **Conditions:** All 12 acceptance checklist items signed off; zero `is_simulated=True` contamination; zero unverified mirrors.
13. **Owner approval field:** `OWNER SIGNATURE / SELECTED OPTION & BUDGET CAP: _______________________ (PENDING / UNSIGNED)`
14. **Decision date field:** `DECISION DATE: PENDING — NOT YET DECIDED`
15. **Decision evidence reference:** [DATASET_PROVENANCE_AND_LICENSING_ASSESSMENT.md](./DATASET_PROVENANCE_AND_LICENSING_ASSESSMENT.md); Status: **`PENDING_OWNER_DECISION`**.

---

## Package 3 — `AI-003`: GPU & Model Training Budget

1. **Decision statement:** Approve compute tier, experiment tracking, model storage, and hard spend cap for future `CropVision` training/evaluation (only *after* `AI-002` cleared dataset exists).
2. **Current state:** **`PENDING_OWNER_DECISION`** *(Readiness: `BLOCKED_BY_DEPENDENCY` — zero cleared datasets exist; spending now produces zero value)*.
3. **Evidence:** `ml/requirements-train.lock` (CPU smoke verified historically in CI Run `#34` — zero GPU runs executed); local host `~2.33 GiB` free disk, no CUDA.
4. **Missing evidence:** Actual dataset size (`AI-002`), epochs/model sweeps required, live GPU hourly quotes, egress/transfer fees, evaluation run volume.
5. **Options Comparison:**

| Compute Tier | Training Workload | Inference Workload | Reproducibility | Budget Control | Key Limitation |
| --- | --- | --- | --- | --- | --- |
| **1. CPU-only dev (CI / existing)** | Unit/smoke tests only | Acceptable for small ONNX CPU | High (`requirements-train.lock`) | `\$0` extra | Impractical for full CNN/ViT training |
| **2. Existing local host (`~2.33 GiB`, no CUDA)** | **Unsuitable** | Dev mock only | Poor (disk/RAM limits) | `\$0` | Cannot hold datasets or PyTorch CUDA |
| **3. Free-tier cloud notebooks** | Small exploratory PoCs only | Not prod | Low (ephemeral/session limits) | `\$0` | **Do NOT assume quota stability, availability, or data privacy** |
| **4. Short-duration rented GPU (spot/on-demand)** | **Best fit for Wave 1 fine-tuning** | Export ONNX → CPU serving | High (scripted IaC + SHA-256) | Hard billing cap | Requires IAM/private bucket + egress control |
| **5. Dedicated GPU infrastructure** | Multi-crop continuous training | Low-latency large scale | High | High fixed commitment | Premature before pilot ROI |

6. **Benefits / Risks:** Option 4 caps spend tightly and avoids idle fixed bills; renting before `AI-002` wastes budget.
7. **Costs / resource categories:** GPU runtime hours, artifact storage, MLflow tracking host, data-transfer/egress, evaluation compute, billing alerts (`COST_NOT_VERIFIED`).
8. **Dependencies:** Strictly downstream of **`AI-001`**, **`AI-002`**, **`AI-004`**, **`INF-001`**.
9. **Reversibility:** High for short-duration rented GPU; low for reserved/dedicated hardware.
10. **Recommended option:** Keep **CPU-only dev** now; approve **Option 4** (short-duration rented GPU with hard stop-loss billing alert) *only after* `AI-002` clears a dataset.
11. **Conditions:** Hard billing cap, private encrypted dataset bucket (`INF-001`), pinned lockfile + Git SHA + MLflow run ID reproducibility.
12. **Owner approval field:** `OWNER SIGNATURE / SELECTED OPTION & SPEND CAP: _______________________ (PENDING / UNSIGNED)`
13. **Decision date field:** `DECISION DATE: PENDING — NOT YET DECIDED`
14. **Decision evidence reference:** [INDEPENDENT_MODEL_EVALUATION_PROTOCOL.md](./INDEPENDENT_MODEL_EVALUATION_PROTOCOL.md); Status: **`PENDING_OWNER_DECISION`**.

---

## Package 4 — `AI-004`: Agricultural Expert Validation Engagement

1. **Decision statement:** Authorize outreach, credential verification, NDA/COI process, and budget for qualified agricultural experts and future NARS institutional collaboration.
2. **Current state:** **`PENDING_OWNER_DECISION`** *(Readiness: `READY_FOR_OWNER_REVIEW`; **zero** outreach, contracts, or endorsements exist)*.
3. **Evidence:** [AGRICULTURAL_VALIDATION_FRAMEWORK.md](./AGRICULTURAL_VALIDATION_FRAMEWORK.md), [EXPERT_VALIDATION_CHECKLIST.md](../research/EXPERT_VALIDATION_CHECKLIST.md), [AGRONOMIC_EXPERT_VALIDATION_PROTOCOL.md](../phase17_2/AGRONOMIC_EXPERT_VALIDATION_PROTOCOL.md).
4. **Missing evidence:** Expert CVs/degrees, COI disclosures, honoraria proposals, institutional MoUs, native-speaker review quotes (`ha`/`yo`/`ig`/`fr`).
5. **Required Qualifications (5 Roles):** Plant Pathologist (diagnosis/lab adjudication), Certified Agronomist (Nigeria cereal experience), Agricultural Extension Officer (ADP/cooperative credential), Independent ML Evaluator (custody-separated from training author), Nigerian Research Institution (IAR/NCRI/IITA-domain mandate — **no partnership claimed**).
6. **9-Item Engagement Specification:** Required expertise, review scope (calendars/KB/pest rules/taxonomy/dual labeling), deliverables (signed checklists, kappa scores, adjudication logs), COI declaration, NDA/confidentiality, compensation category (honorarium/institutional grant — unquoted), strict RBAC/data-access boundaries, written sign-off authority, blinded review methodology.
7. **Options:** (1) Independent certified agronomists (dual review) for pilot safety; (2) Formal NARS institutional partnership; (3) Phased — independent agronomists first, formal NARS partnership for GA/ML validation.
8. **Benefits / Risks:** Option 3 balances turnaround speed with institutional rigor; delaying keeps all agronomic rules `DRAFT_PENDING_NARS_VALIDATION`.
9. **Costs / resource categories:** Reviewer honoraria, plant-pathology lab confirmation fees (optional), translation/native-speaker review, institutional partnership overhead (`COST_NOT_VERIFIED`).
10. **Dependencies:** Blocks final `AI-001` taxonomy, `AI-002` expert labeling, `AI-003` promotion readiness, `PILOT-003` (Gate 12).
11. **Reversibility:** High before contract execution; contractual terms govern post-signing.
12. **Recommended option:** **Option 3** (phased dual-agronomist engagement first, NARS partnership for GA).
13. **Conditions:** Credential & COI verification before granting `AGRONOMIST` RBAC access; zero unverified chemical-dosage sign-off rule.
14. **Owner approval field:** `OWNER SIGNATURE / OUTREACH & BUDGET AUTHORIZATION: _______________________ (PENDING / UNSIGNED)`
15. **Decision date field:** `DECISION DATE: PENDING — NOT YET DECIDED`
16. **Decision evidence reference:** [AGRICULTURAL_VALIDATION_FRAMEWORK.md](./AGRICULTURAL_VALIDATION_FRAMEWORK.md); Status: **`PENDING_OWNER_DECISION`**.
