# Phase 22 Track B8 — Agricultural Validation Framework

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B8 — Workstream B8.1
**Date:** `2026-12-25`
**Evidence Status:** `PROPOSED` — Protocol designed; **zero** external experts engaged, **zero** field trials executed, and **zero** endorsements claimed (`AI-004` = `PENDING_OWNER_DECISION`).

> **Cross-References:** Builds on [AGRONOMIC_EXPERT_VALIDATION_PROTOCOL.md](../phase17_2/AGRONOMIC_EXPERT_VALIDATION_PROTOCOL.md), [EXPERT_VALIDATION_CHECKLIST.md](../research/EXPERT_VALIDATION_CHECKLIST.md), and [FARMER_FIELD_VALIDATION_PROTOCOL.md](../research/FARMER_FIELD_VALIDATION_PROTOCOL.md).

---

## 1. Fundamental Diagnostic Distinctions

Image-based plant health screening is **not** equivalent to agronomic diagnosis. Every GEOBAL workflow, UI banner, and evaluation protocol must preserve these four distinct evidentiary tiers:

| Tier | Definition | What It Can Establish | What It Cannot Establish |
| --- | --- | --- | --- |
| **1. Visual Classification (Image-Based Prediction)** | Automated scoring of RGB pixels from a smartphone photograph against a finite class taxonomy (`CropVision`, currently `NOT_TRAINED`). | Visual similarity to training labels inside the supported class list. | Causal pathogen identity, co-infections, latent/systemic infections, root damage, nutrient vs pathogen disambiguation, or safe chemical treatment. |
| **2. Field Symptom Observation** | Structured human scouting note (`Observation`, `FieldReport`) covering distribution pattern, stem/root check, crop history, and weather. | Symptom morphology, patch vs uniform distribution, field incidence/severity estimate, and differential hypotheses. | Microscopic/molecular pathogen confirmation for look-alike blights, viruses, or bacterial vs fungal streaks. |
| **3. Agronomic Differential Diagnosis** | Qualified agronomist or extension-assisted field assessment combining symptom distribution, growth stage, cultivar resistance, soil/weather context, and agronomic history (`ExpertReview`). | Actionable field-level triage, integrated pest management (IPM) guidance, and escalation need. | Definitive species/strain proof where symptoms converge without laboratory assay. |
| **4. Laboratory-Confirmed Diagnosis** | Physical sample analysis (microscopy, culturing, lateral-flow/ELISA strip, or PCR) conducted by an accredited plant pathology laboratory or NARS diagnostic center. | Definitive causal agent identity (ground-truth gold standard for high-ambiguity classes). | Immediate field-scale coverage for every smallholder plot (cost/turnaround constraints). |

---

## 2. Field & Environmental Factors Affecting Symptom Appearance

Validation datasets and evaluation protocols must explicitly record and stratify across six known sources of diagnostic ambiguity:

1. **Crop growth stage (`crop_cycles` / `crop_calendars`):**
   - Early seedling damping-off, vegetative foliar lesions, tasseling/booting panicle damage, and physiological grain-fill senescence present markedly different visual patterns.
   - Late-season natural senescence can trigger false-positive blight or nutrient-stress predictions if not stratified by phenology (`EMERGENCE`, `VEGETATIVE`, `TILLERING`, `FLOWERING`/`BOOTING`, `GRAIN_FILL`/`MATURITY`).
2. **Symptom lookalikes (biotic and abiotic confusers):**
   - **Nutrient deficiencies:** Nitrogen (lower-leaf V-shaped chlorosis), Phosphorus (purpling), Potassium (marginal scorching), Zinc/Iron (interveinal chlorosis) can closely mimic early fungal/viral streaking.
   - **Water stress & waterlogging:** Leaf rolling, wilting, and chlorosis mimic vascular wilts and root rot.
   - **Chemical injury / herbicide drift:** Scorching, bleaching, and distorted whorls mimic foliar necrosis or viral mosaic.
   - **Insect feeding & mechanical damage:** Stem borer "deadheart", Fall Armyworm windowpaning, bird/hail tearing, and wind shredding can resemble fungal lesion margins.
   - **Co-infections:** Real smallholder plots frequently exhibit simultaneous pest damage, nutrient deficiency, and fungal lesions on the same leaf.
3. **Regional & seasonal variation:**
   - Symptom severity shifts between humid/rainfed southern corridors, Guinea Savanna transition zones, and dryland Sudan/Sahel zones (e.g., Striga pressure, Harmattan dust coating leaves, drought interaction).
   - Cultivar genetics (local landraces vs improved/tolerant hybrids) alter lesion color and sporulation intensity.
4. **Image capture conditions (`ml/inference/quality.py`):**
   - Direct tropical midday glare/overexposure, deep canopy shade, motion blur, out-of-focus macro shots, heavy dust/dew droplets, cluttered soil/hand/shoe backgrounds, inconsistent leaf distance, and aggressive WhatsApp/mobile JPEG recompression.
   - Current deterministic quality gate checks minimum resolution (`160px`), brightness (`35.0–225.0`), and Laplacian blur variance (`45.0`), and forces recapture (`POOR_QUALITY_RECAPTURE`) — note these thresholds are **uncalibrated** against real Nigerian field images (`NOT_VERIFIED`).
5. **Single-leaf vs whole-plant vs field-pattern context:**
   - A close-up leaf photo omits spatial pattern information (uniform across field → likely abiotic/nutrient/weather; scattered edge foci → likely pest/pathogen introduction).
6. **Human escalation trigger:**
   - Any prediction with low confidence, high entropy, image quality failure, unsupported crop/stage, high severity, or suspected lookalike must emit `UNCERTAIN_HUMAN_REVIEW_REQUIRED` (or `NOT_TRAINED`) and route to extension/agronomist triage rather than surfacing a definitive label.

---

## 3. Five-Role Validation Protocol & Qualification Matrix

Not every agricultural actor holds equivalent diagnostic authority. GEOBAL defines five distinct roles with explicit qualification criteria and verification evidence required **before** any future pilot validation begins:

| Role | RBAC Role (`services/api`) | Permitted Validation Responsibilities | Prohibited Actions | Minimum Qualifications (Future) | Required Verification Evidence |
| --- | --- | --- | --- | --- | --- |
| **1. Farmer / Field Observer** | `FARMER` / `FARM_MANAGER` | Capture consent-covered field photos, log crop cycle/growth stage/location pattern, flag perceived severity, provide usability & comprehension feedback. | Must not act as ground-truth pathogen labeler for ML evaluation sets; must not prescribe chemical treatments. | Active cultivation of target crop in approved pilot geography; completed onboarding & informed consent (`LEG-002`). | Signed/recorded consent record (pending `LEG-002`) + cooperative membership reference. |
| **2. Agricultural Extension Officer** | `EXTENSION_OFFICER` | Verify field framing & capture SOP compliance, gather whole-plant/field-distribution context, triage routine quality failures, escalate uncertain/severe cases, collect structured usability notes. | Must not unilaterally certify definitive laboratory-equivalent ground truth for ambiguous lookalike classes; must not override banned-chemical refusals. | Recognized agricultural extension training (e.g., ADP/cooperative extension credential, HND/BSc Agriculture, or equivalent verified field service record) + GEOBAL SOP training. | Employer/ADP/cooperative verification letter + training completion record. |
| **3. Qualified Agronomist / Plant Pathologist** | `AGRONOMIST` | Conduct blinded visual + contextual review (`ExpertReview`), adjudicate extension escalations, validate draft agronomic calendars/KB articles (`DRAFT_PENDING_NARS_VALIDATION`), approve/reject candidate ground-truth labels, request lab confirmation when uncertain. | Must not approve model promotion without independent evaluation metrics; must not endorse unverified pesticide dosages. | Degree in Agronomy, Plant Pathology, Crop Protection, or Entomology (BSc/MSc/PhD) **plus** documented Nigeria cereal crop field experience (minimum years to be set under `AI-004`). Lab-adjudication reviewer should hold plant pathology specialization. | Verified academic/professional credentials (e.g., institutional affiliation or registry ID), COI disclosure, signed confidentiality/review NDA. |
| **4. Independent Model Evaluator** | `RESEARCHER` *(custody-separated)* | Hold custody of sealed external test set, execute reproducible leakage checks & metrics (`ml/evaluation/metrics.py`), verify subgroup/calibration/OOD behavior, audit model card & promotion gate compliance. | Must not train the candidate model being evaluated; must not tune thresholds on the sealed independent test set; must not bypass agronomist sign-off. | Documented ML evaluation competence (statistics, CV generalization, leakage auditing) + organizational independence from training run author. | Signed evaluation protocol adherence log + immutable SHA-256 test-set custody receipt. |
| **5. GEOBAL Technical Team** | `GLOBAL_ADMIN` *(MFA)* | Maintain software/security controls, EXIF stripping, audit logs, dataset manifests, rollback switches (`MODEL_UNAVAILABLE`), and honest `NOT_TRAINED` UI banners. | Must not alter ground-truth labels, skip evaluation gates, self-approve `AI-001`–`AI-004`, or suppress uncertainty/safety warnings. | Assigned project engineering role + MFA enforcement for `ml:promote`. | Git commit SHA, CI logs, audit log trail (`audit_logs`). |

---

## 4. Escalation & Disagreement Resolution Workflow

1. **Dual-review labeling (future dataset curation):** Each candidate image entering validation or test partitions should be independently reviewed by at least **two** qualified agronomists blinded to model predictions and each other's labels.
2. **Adjudication:** Disagreements (or `UNCERTAIN` votes) escalate to a **senior plant pathologist / third adjudicator**; unresolved images stay tagged `AMBIGUOUS_EXCLUDED` or trigger physical **lab confirmation** rather than forced majority guessing.
3. **Inter-rater reliability:** Track Cohen's kappa (2 reviewers) or Fleiss' kappa (>2 reviewers) per crop and class prior to declaring any label set "expert-verified."
4. **Live pilot escalation:** Any high-severity finding, repeated uncertain submissions in the same ward/LGA, suspected outbreak of a regulated pest, or potential pesticide misuse query escalates immediately to human extension/agronomist review (outside automated LLM responses).

---

## 5. Honesty & Non-Engagement Declaration

- **Evidence Status:** `PROPOSED` (framework design only).
- **External Experts Engaged:** **NONE (0)** — no agronomist, plant pathologist, ADP office, or NARS institution has been contacted, contracted, or signed an NDA.
- **Institutional Endorsements:** **NONE (0)** — zero external validation or endorsement is claimed.
- **Field Validation Data:** **NONE (0 records)** — `ExpertReview` workflows exist in code (`services/api/app/api/diagnoses.py`), but zero real farmer observations exist.
- **Governing Decision:** `AI-004` remains **`PENDING_OWNER_DECISION`**.
