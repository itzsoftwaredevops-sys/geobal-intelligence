# Phase 22 Track B8 — Initial Crop and Disease-Class Scope

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B8 — Workstream B8.2
**Date:** `2026-12-25`
**Evidence Status:** `PROPOSED` / `BLOCKED_BY_OWNER_DECISION` (`AI-001` = `PENDING_OWNER_DECISION`, `AI-002` = `PENDING_OWNER_DECISION`, `AI-004` = `PENDING_OWNER_DECISION`).

> **Scope Rule:** Zero datasets have been downloaded or cleared (`0 B`), zero models are trained (`NOT_TRAINED`), and zero disease classes have verified expert-labeled field evidence in this repository. All candidate classes below are **proposals requiring NARS/agronomist confirmation** before dataset acquisition.

---

## 1. Suitability Assessment: Maize, Rice, and Sorghum

| Criterion | **Maize (*Zea mays*)** | **Rice (*Oryza sativa / O. glaberrima*)** | **Sorghum (*Sorghum bicolor*)** |
| --- | --- | --- | --- |
| **Agricultural relevance (Nigeria)** | Staple cereal cultivated widely across Northern/Southern Guinea, Derived Savanna, and Rainforest zones (`PARTIALLY_VERIFIED` — see [NIGERIAN_PILOT_GEOGRAPHY_ASSESSMENT.md](./NIGERIAN_PILOT_GEOGRAPHY_ASSESSMENT.md)). | Major dietary staple spanning rainfed upland, lowland hydromorphic (*fadama*), and irrigated ecologies (`PARTIALLY_VERIFIED`). | Core dryland food-security cereal in Sudan and Guinea Savannas with strong drought resilience (`PARTIALLY_VERIFIED`). |
| **Common field-observable issues (candidates)** | Fall Armyworm (FAW) foliar feeding damage, Northern Corn Leaf Blight (NCLB), Gray Leaf Spot (GLS), Common Rust, Maize Streak Virus (MSV). | Rice Blast (leaf/panicle), Bacterial Leaf Blight (BLB), Brown Spot, Leaf Scald, Rice Yellow Mottle Virus (RYMV). | Sorghum Anthracnose, Leaf Blight, Zonate/Rough Leaf Spot, Covered Kernel Smut, Striga parasitism (whole-plant context). |
| **Important non-disease lookalikes** | Nitrogen/phosphorus/zinc deficiency, drought leaf rolling, herbicide drift, stem borer damage, hail/mechanical shredding, natural senescence. | Iron toxicity (bronzing), nitrogen chlorosis, zinc deficiency, salinity scorch, waterlogging stress, drought tip burn. | Drought stress purpling/scorching, nutrient chlorosis, bird/midge panicle damage, aphid honeydew/sooty mold, senescence. |
| **Relevant growth stages (`seed.py` draft)** | Emergence (`0–10d`), Vegetative (`11–55d`), Tasseling/Silking (`56–75d`), Grain Fill/Harvest (`76–115d`). | Establishment (`0–20d`), Tillering (`21–60d`), Panicle/Flowering (`61–90d`), Maturity (`91–125d`). | Emergence (`0–12d`), Vegetative (`13–55d`), Booting/Flowering (`56–85d`), Maturity (`86–125d`). |
| **Image-based detection feasibility** | **Moderate–High** for distinct mid/late foliar patterns (FAW windowpaning, NCLB cigar lesions, MSV streaks); **Low** for early/latent stages or mixed stress. | **Moderate** for classic blast diamonds and brown spots; **Lower** for differentiating BLB vs leaf scald vs nutrient/iron toxicity in wet glare conditions. | **Low–Moderate** due to tall canopy occlusion, glare on narrow leaves, less distinct early foliar lesions, and lower public dataset maturity. |
| **Dataset availability considerations** | Best-represented of the three in public academic literature (still mostly North American / lab backgrounds — severe Nigerian domain shift; licenses unverified in repo). | Moderate public literature coverage (mostly Asian varieties/paddies — ecological/cultivar shift; licenses unverified). | **Scarce** public field-collected datasets compared to maize and rice; likely requires dedicated consented Nigeria field collection (`NOT_VERIFIED`). |
| **Ambiguity & misclassification risk** | **Medium** — MSV vs zinc deficiency streaks; NCLB vs Southern Corn Leaf Blight vs GLS; FAW vs stem borer early feeding. | **High** — BLB vs physiological leaf burn/iron toxicity; Brown Spot vs nutritional stress; glare/water reflection in paddies. | **High** — overlapping fungal leaf spots; anthracnose vs drought/heat necrosis; sparse reference data raises silent OOD risk. |
| **Expert validation requirements** | Dual certified agronomist review (IAR/IITA/NARS cereal specialists) + optional lab confirmation for viral/bacterial lookalikes. | Dual rice pathologist review (e.g., NCRI-domain specialists) + soil/paddy water context. | Dual dryland-cereal agronomist review (e.g., IAR-domain specialists) + whole-plant/panicle capture SOP. |
| **Initial controlled evaluation suitability** | **Best candidate for first single-crop AI track** (after human-in-the-loop data collection). | **Second-wave candidate** once field ecology & lookalike protocol are validated. | **Defer AI track** until sufficient consented field imagery is collected during human-in-the-loop pilot. |

---

## 2. Proposed Disease-Class Taxonomy (Separated by Evidence Tier)

> **Critical Governance Rule:** No class is approved for farmer-facing automated prediction today. Evidence tiers separate research hypotheses from pilot-eligible classes.

### Group A — Candidate Classes Requiring Research (`PROPOSED`)

| Crop | Candidate Class | Visual Feature Hypothesis | Required Verification Before Moving to Group B/C |
| --- | --- | --- | --- |
| **Maize** | `maize_healthy` | Absence of acute foliar lesions/chlorosis/feeding | Representative growth-stage & cultivar diversity |
| **Maize** | `maize_fall_armyworm_damage` | Irregular windowpaning / ragged whorl feeding + frass | Distinguish from stem borer / grasshopper / hail |
| **Maize** | `maize_northern_leaf_blight` | Long grayish-green/tan cigar-shaped lesions | Distinguish from GLS, Southern blight, drought scorch |
| **Maize** | `maize_common_rust` | Raised cinnamon-brown pustules on both leaf surfaces | Distinguish from Southern rust & necrotic spots |
| **Maize** | `maize_streak_virus` | Narrow broken chlorotic streaks parallel to veins | Confirm vs zinc/magnesium interveinal chlorosis |
| **Rice** | `rice_healthy` | Uniform stage-appropriate green canopy | Distinguish irrigated vs upland shades |
| **Rice** | `rice_blast` | Spindle/diamond lesions with gray center & dark margin | Confirm vs Brown Spot & early water stress |
| **Rice** | `rice_bacterial_leaf_blight` | Wavy yellow-to-gray marginal necrosis from leaf tip | Distinguish vs drought tip burn / iron toxicity |
| **Rice** | `rice_brown_spot` | Small oval dark-brown spots, often yellow halo | Distinguish vs blast & nutrient deficiency |
| **Sorghum** | `sorghum_healthy` | Intact waxy/green leaves & panicles | Account for cultivar color & Harmattan dust |
| **Sorghum** | `sorghum_anthracnose` | Small circular/elliptic spots with dark red/purple margin | Confirm vs zonate/rough leaf spot & heat stress |
| **Sorghum** | `sorghum_leaf_blight` | Large elongated tan/purple-bordered lesions | Confirm vs drought necrosis & anthracnose |
| **Sorghum** | `sorghum_covered_kernel_smut` | Greyish-brown smut sori replacing grains inside panicle | Whole-panicle capture protocol & NARS confirmation |
| **All** | `unknown_or_ood` | Non-crop, blurry, extreme glare, unseen condition | Mandatory abstention / human-review fallback |

### Group B — Classes Supported by Identified, Traceable, License-Cleared Datasets (`NONE`)
- **Count: `0` classes.** (`NOT_VERIFIED` — zero datasets exist in repository; candidate public datasets require canonical license & provenance audit under `AI-002` — see [DATASET_PROVENANCE_AND_LICENSING_ASSESSMENT.md](./DATASET_PROVENANCE_AND_LICENSING_ASSESSMENT.md).)

### Group C — Classes with Adequate Expert-Labelled Evidence (`NONE`)
- **Count: `0` classes.** (`NOT_VERIFIED` — zero dual-agronomist-labeled field images exist; requires `AI-004` engagement and consented collection under `LEG-001`/`LEG-002`.)

### Group D — Classes Suitable for a Future Controlled Pilot (`BLOCKED_BY_OWNER_DECISION`)
- **Operational Pilot Launch Mode (Recommended):** **0 automated AI classes** — `CropVision` stays strictly `NOT_TRAINED` while extension officers and agronomists use GEOBAL in human-in-the-loop mode.
- **Potential First Narrow AI Shadow-Mode Shortlist *(pending `AI-001`, `AI-002`, `AI-004`)*:** Maize only — `maize_healthy`, `maize_fall_armyworm_damage`, `maize_northern_leaf_blight`, `maize_streak_virus`, plus mandatory `unknown_or_ood` abstention. *(Reconciles earlier [AI_PILOT_READINESS_PLAN.md](../phase18/AI_PILOT_READINESS_PLAN.md) shortlist by deferring Rice & Sorghum automated tracks until Maize methodology is validated.)*

### Group E — Unsupported / Out-of-Scope Classes (`OUT_OF_SCOPE`)
Must explicitly **NOT** be claimed or classified from single smartphone leaf photos:
- Asymptomatic / latent pre-symptom infections.
- Root, collar, and soilborne pathogens requiring excavation or lab assay (e.g., nematodes, hidden stalk rots).
- Definitive differentiation of visually identical viral strains, bacterial vs fungal co-infections, or specific herbicide active ingredients.
- Soil nutrient quantitative deficiency levels (ppm / kg-ha fertilizer prescriptions).
- Safe pesticide chemical prescriptions, dosages, spray intervals, or tank mixes (`agro_advisor.py` actively refuses these).
- Yield loss guarantees or insurance/credit loss certification from unvalidated images.
- Non-target crops outside the approved scope (`cassava`, `yam`, `cowpea`, `tomato`, etc.).

---

## 3. Recommended Minimum Scope & Trade-Offs

| Option | Scope | Benefits | Risks / Trade-Offs | Recommendation |
| --- | --- | --- | --- | --- |
| **Option 1 — Human-in-the-Loop First (`0` AI classes at pilot start)** | Maize/Rice/Sorghum data collection & extension triage; `CropVision` remains `NOT_TRAINED`. | Zero false-confidence harm; captures real Nigerian field images with metadata; tests offline PWA & workflows before GPU spend. | Requires funded extension/agronomist review capacity; delays automated diagnosis headline. | **Recommended immediate controlled-pilot launch mode** |
| **Option 2 — Maize-Only Narrow AI Track (4 classes + OOD)** | Add shadow-mode Maize model *only after* consented field dataset & dual labeling. | Best public/agronomic feasibility; manageable labeling budget; validates full anti-leakage & promotion pipeline end-to-end. | Leaves Rice and Sorghum farmers on human-triage only during Wave 1. | **Recommended first ML track (`AI-001` / `AI-002`)** |
| **Option 3 — Simultaneous 3-Crop AI Track (13 classes + OOD)** | Train Maize, Rice, and Sorghum together immediately. | Broader initial marketing coverage. | Severe Sorghum/Rice data scarcity; high annotation cost; high lookalike & OOD failure risk. | **Not recommended** for Wave 1 |
