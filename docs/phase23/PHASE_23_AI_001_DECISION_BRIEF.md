# Phase 23 Decision Brief — `AI-001`: Initial Crop & Disease Classification Scope

**Review Sequence:** **`#8 of 8`** | **Readiness:** `READY_FOR_OWNER_REVIEW` | **Register Status:** **`PENDING_OWNER_DECISION`**

---

- **Decision ID:** `AI-001`
- **Decision title:** Initial Pilot Operating Mode & Candidate Crop / Disease Scope
- **Executive summary:** Choose the initial operating mode (`human-in-the-loop` with `CropVision = NOT_TRAINED` vs future narrow ML research track) and candidate crop shortlist (**Maize**, **Rice**, **Sorghum**) to submit for expert confirmation (`AI-004`). **Does NOT approve Maize-only AI scope automatically.**
- **Business justification:** Prevents premature multi-crop sprawl, false-confidence agricultural harm, and wasted dataset/GPU spend.
- **Current implementation state:** **`0` downloaded datasets (`0 B`), `0` trained models, `0` verified production disease classes.** `CropVision` defaults strictly to `NOT_TRAINED` across API, microservice, and UI.
- **Verified technical evidence:** [INITIAL_CROP_AND_DISEASE_SCOPE.md](../phase22/INITIAL_CROP_AND_DISEASE_SCOPE.md), [AI_001_TO_AI_004_OWNER_DECISION_PACKAGES.md](../phase22/AI_001_TO_AI_004_OWNER_DECISION_PACKAGES.md), `ml/inference/engine.py`, `services/api/app/api/ml.py`.
- **Evidence limitations:** Zero accuracy, precision, recall, F1, or diagnostic metrics exist; public dataset licenses remain unverified (`AI-002`); zero NARS taxonomy sign-off (`AI-004`).
- **Dependencies:** Upstream for `AI-004`, `AI-002`, `AI-003`, `PILOT-001`, and `PILOT-003`.
- **6-Tier Class Maturity Distinction (Zero Classes Above Tier 2 Today):**
  1. Candidate crop (`maize`, `rice`, `sorghum` — draft seed catalog)
  2. Candidate disease class (13 + `unknown_or_ood` proposed in B8 Group A — **`PROPOSED`**)
  3. Expert-validated class (**`0`**)
  4. Dataset-supported class (**`0`**)
  5. Trained model class (**`0`**)
  6. Independently validated production class (**`0`**)
- **Crop Comparison (12 Review Areas — Summary):**
  - **Maize:** Strongest multi-zone relevance & public literature feasibility (still lab-to-field shift); moderate-high visual distinctiveness for FAW/NCLB/MSV; nutrient/streak lookalikes remain; best *research* candidate for first narrow ML wave.
  - **Rice:** High Nigeria relevance (*fadama*/lowland/upland); higher visual lookalike ambiguity (BLB vs iron toxicity/tip burn) & paddy glare; Asian dataset domain shift.
  - **Sorghum:** Vital dryland Sudan/Sahel food-security crop; scarce public field datasets, tall-canopy occlusion, high fungal spot overlap — highest risk for Wave 1 ML.
- **Available alternatives:**
  - **Option A:** **Human-in-the-loop workflow first** (`CropVision = NOT_TRAINED`; `0` automated classes at pilot launch; collect consented data before selecting ML track).
  - **Option B:** Option A + designate **Maize** (`healthy`, `FAW`, `NCLB`, `MSV`, `unknown_or_ood`) as candidate Wave 1 *research* track pending `AI-004` + `AI-002`.
  - **Option C:** Designate all 3 crops (**Maize + Rice + Sorghum**) simultaneously for Wave 1 ML.
  - **Option D:** Defer scope selection.
- **Benefits and disadvantages:** **Option A/B** eliminate false-confidence risk and focus scarce labeling resources; **Option C** widens marketing scope at extreme annotation/OOD failure risk.
- **Financial implications:** **\$0** now; labeling & GPU cost (`AI-002`/`AI-003`) multiply steeply with crop/class count (*unquoted*).
- **Security implications:** Enforces honest `NOT_TRAINED` banner and `UNCERTAIN_HUMAN_REVIEW_REQUIRED` abstention rather than fabricated labels.
- **Privacy implications:** Any future image collection requires `LEG-001`/`LEG-002` consent & `media.py` EXIF/GPS strip.
- **Operational implications:** Pilot runs safely on human extension/agronomist triage while proving offline PWA & sync workflows first.
- **Agricultural safety implications:** Explicitly excludes Group E unsupported items (asymptomatic infections, root/soilborne pathogens, NPK prescriptions, pesticide dosages, yield guarantees).
- **Recommended option (`PROPOSED — NOT OWNER APPROVED`):** **Option B** (human-in-the-loop pilot launch with `CropVision = NOT_TRAINED`, plus proposing Maize-only as the first *research & validation* track for `AI-004` review — **NOT** approving Maize-only AI training yet).
- **Justification:** Protects farmers from unvalidated AI predictions while giving `AI-004` and `PILOT-001` a clear anchor proposal.
- **Residual risks:** Rice and Sorghum growers remain human-triage-only during any initial Maize ML research wave.
- **Conditions precedent:** Written `AI-004` expert confirmation of final taxonomy + `AI-002` dataset clearance before any download or training.
- **Required verification gates:** Completed Group B/C/D transitions + sealed `EXTERNAL_OOD` test + agronomist sign-off before any farmer-facing prediction.
- **Reversibility:** High (before data acquisition begins).
- **Rollback strategy:** Keep `CropVision = NOT_TRAINED` / `MODEL_UNAVAILABLE` + human review queue.
- **Consequences of deferral:** Blocks `AI-004` final review sheet, `AI-002`, and `PILOT-001` crop-zone matching.
- **Consequences of rejection:** Cannot charter dataset curation or future ML validation.
- **Authorization boundaries:** **Does NOT authorize** dataset downloads, GPU training, marketing AI diagnosis claims, or skipping `AI-004`.
- **Expiry or reassessment conditions:** Reassess after `AI-004` expert review or Wave 1 pilot audit.
- **Explicit owner response template:** Use [PHASE_23_OWNER_RESPONSE_TEMPLATE.md](./PHASE_23_OWNER_RESPONSE_TEMPLATE.md) (`Decision ID: AI-001`).

---

## Phase 23.1 Owner Decision Addendum (`2026-12-25`)

- **Selected Option:** **`Option C`** — **Human-in-the-loop first, followed by maize-first AI research and evidence-driven crop expansion.**
- **Option-Letter Reconciliation:** Historical brief labeled simultaneous 3-crop AI as Option C and human-in-the-loop + maize-first research as Option B; preserved historically without rewriting. The owner's explicit **Option C** selection **is NOT simultaneous 3-crop AI** — it retains `maize, rice, sorghum` in the research portfolio, selects **human-in-the-loop-first** operational direction (operations NOT yet authorized), designates **maize** as first AI research crop, and keeps rice/sorghum expansion evidence-dependent (`PRODUCTION_DIAGNOSTIC_CLASSES = 0`).
- **Separated Statuses:** `OWNER_DECISION_OUTCOME: APPROVE_WITH_CONDITIONS` | `PLANNING_AUTHORIZATION: AUTHORIZED_WITH_CONDITIONS` | `IMPLEMENTATION_AUTHORIZATION: NOT_AUTHORIZED` | `OPERATIONAL_VERIFICATION: NOT_VERIFIED` | `OPERATIONAL_BLOCKER: OPEN` | `DECISION_RECORD_STATUS: RECORDED`.
- **Owner Role / Date / Budget:** `Project Owner` | `2026-12-25` | `$0 — no spend authorized`.
- **Explicit Instruction:** *"No other owner decision, GitHub push or deployment is authorized. Record this decision subject to governance validation."*
- **Key Boundary:** No dataset downloads, annotation, training, GPU spend, real farmer data, production diagnosis, autonomous recommendations, or accuracy claims authorized. Full record: [PHASE_23_OWNER_DECISION_SESSION_RECORD.md](./PHASE_23_OWNER_DECISION_SESSION_RECORD.md).
