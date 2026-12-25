# Phase 22 Track B8 — Dataset Provenance and Licensing Assessment

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B8 — Workstream B8.3
**Date:** `2026-12-25`
**Decision Status:** `AI-002` = **`PENDING_OWNER_DECISION`** *(No dataset downloaded, licensed, purchased, or approved for training.)*

> **Strict Licensing Rule:** Public availability on GitHub, Kaggle, Zenodo, or Figshare does **not** grant commercial-use rights, nor does it clear underlying third-party photo copyrights or privacy obligations. Every dataset requires direct legal/license verification **before** download or training ingestion.

---

## 1. Repository Dataset Inventory (Direct Inspection — `2026-12-25`)

- **Downloaded datasets inside repository:** **`0` (`0 bytes`)**.
- **`ml/datasets/` contents:** `__init__.py` and `splitting.py` only (no `raw/` or `processed/` image directories; excluded by `.gitignore`).
- **Existing test fixtures:** Synthetic in-memory JPEG/PNG buffers generated inside pytest (`test_ml_pipeline.py`, `test_observations_and_uploads.py`, `test_pillow_security_controls.py`). **Zero real agricultural photos exist in the repo.**

---

## 2. Candidate Pre-Acquisition Dataset Assessment

*(Access date for external bibliographic metadata checked via web search: `2026-12-25`. Canonical dataset archives were **NOT** downloaded, so exact file counts, hashes, per-image licenses, and mirror consistency remain `NOT_VERIFIED`.)*

| Attribute | **PlantVillage** | **PlantDoc** | **CGIAR / IITA / FAO Open Research Datasets** | **GEOBAL Pilot Field Observations** |
| --- | --- | --- | --- | --- |
| **Publisher / Source** | Penn State / EPFL — Hughes & Salathé (`arXiv:1511.08060`, 2015); Mohanty et al. (*Frontiers in Plant Science*, 2016) | IIT Delhi — Singh et al. (CoDS-COMAD 2020; `arXiv:1911.10317`) | Various CGIAR centers (IITA, AfricaRice, ICRISAT), FAO *(no specific dataset selected yet)* | Future consented partner-cooperative collection |
| **Original URL / Reference** | `arXiv:1511.08060` (canonical dataset host mirrors vary — verify primary archive before use) | `arXiv:1911.10317` / authors' PlantDoc GitHub repository | `NOT_VERIFIED` (dataset-specific DOIs required) | Internal future private bucket (`INF-001`) |
| **Version & Publication Date** | Preprint `2015`; paper `2016` (verify exact mirror release tag) | `CoDS-COMAD 2020` / preprint `2019` (verify exact commit/tag) | `NOT_VERIFIED` | `NOT_YET_COLLECTED` |
| **Crop Coverage (target scope)** | Maize subsets widely cited; **Rice & Sorghum coverage gaps** must be verified on canonical archive | Multi-crop web photos; verify exact Maize/Rice/Sorghum counts on canonical archive | Potential Nigeria/Africa Maize, Rice, Sorghum field plots (dataset-dependent) | Target Maize, Rice, Sorghum |
| **Disease-Class Coverage** | `NOT_VERIFIED` (varies across mirrors; verify against `INITIAL_CROP_AND_DISEASE_SCOPE.md`) | `NOT_VERIFIED` (verify exact class list in canonical repo) | `NOT_VERIFIED` | Will follow `AI-001` & `AI-004` |
| **Verified Image Count** | **`NOT_VERIFIED`** (not downloaded; mirrors diverge) | **`NOT_VERIFIED`** (not downloaded) | **`NOT_VERIFIED`** | **`0`** |
| **Annotation Method** | Expert/research-lab curated class folders | Web-scraped + student/crowd bounding/class labels (`PARTIALLY_VERIFIED`) | Dataset-dependent (typically research plot / specialist) | Dual certified agronomist + adjudication (planned) |
| **Annotator Qualifications** | Not individually audited (`NOT_VERIFIED`) | Not certified plant pathologists (`NOT_VERIFIED`) | Must verify per dataset DOI | Verified under `AI-004` |
| **Geographic Provenance** | Primarily North America / controlled lab setups (poor Nigeria match) | Global web-scraped (unknown origins, missing GPS/season) | Often sub-Saharan Africa / Nigeria (must verify per dataset) | Approved Nigeria pilot state/LGA (`PILOT-001`) |
| **Collection Conditions** | Uniform solid background, detached leaves, controlled lighting (**severe lab-to-field domain shift**) | In-the-wild internet photos, mixed watermarks, varied cameras | Typically field trial plots (may still differ from smallholder phones) | Real smallholder smartphones, natural light, offline compression |
| **License & Permitted Uses** | Search results show **CC BY 4.0** on primary Figshare/repo release (`PARTIALLY_VERIFIED`); third-party Kaggle/HF mirrors sometimes differ or omit provenance | Repo notice states **CC BY 4.0** (`PARTIALLY_VERIFIED`); **WARNING:** underlying images were web-scraped from third-party sites (copyright chain of title requires legal review!) | **Varies per dataset** (`CC BY 4.0`, `CC BY-NC`, custom MTA/open-access terms) — never assume | Owned/licensed solely per counsel-approved consent (`LEG-001`/`LEG-002`) |
| **Commercial-Use Restrictions** | **Re-verify primary release terms** + counsel sign-off before commercial use | **High legal risk** — web-scraped source photos may carry non-CC third-party rights | Often non-commercial (`NC`) or share-alike restrictions — verify per DOI | Must obtain explicit optional opt-in |
| **Redistribution Restrictions** | CC BY 4.0 allows redistribution w/ attribution if canonical source confirmed | Same underlying copyright caveat | Verify per dataset | Strictly private; no raw farmer photo redistribution |
| **Attribution Requirements** | Cite Hughes & Salathé (2015) / Mohanty et al. (2016) + exact release URL | Cite Singh et al. (2020) + exact repo commit | Specific DOI citation required | N/A (consent-governed) |
| **Privacy & Consent Considerations** | Detached leaves (low human PII risk) | Possible faces/hands/watermarks/EXIF in web images | Check for people/GPS in field images | Mandatory EXIF/GPS strip (`media.py`) + opt-in consent (`LEG-002`) |
| **Known Limitations** | Fails sharply on real-field backgrounds, shadows, co-infections & Nigerian cultivars | Noisy labels, duplicates, missing metadata, copyright ambiguity | Access agreements, small sample sizes, research-plot vs farm shift | Requires time, cost, logistics, & ethics review |
| **Verification Status** | **`PARTIALLY_VERIFIED` (metadata) / `NOT_VERIFIED` (canonical archive & legal)** | **`PARTIALLY_VERIFIED` (metadata) / `NOT_VERIFIED` (copyright chain)** | **`NOT_VERIFIED`** | **`BLOCKED_BY_OWNER_DECISION`** |

---

## 3. Mandatory 12-Item Dataset Acceptance Checklist

No dataset (public or pilot-collected) may enter `ml/training/train_cropvision.py` or `dataset_versions` with `license_verified=True` until **all 12 gates** are signed off:

| # | Gate | Verification Requirement | Evidence Required | Owner / Approver | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | **Source authenticity** | Downloaded from canonical publisher URL/DOI (not unverified re-uploads) | Canonical URL, retrieval date, HTTP/archive checksum | Technical Team | `NOT_VERIFIED` |
| 2 | **License compatibility** | Written legal check confirming commercial use, derivative model rights, redistribution, attribution | Saved license text + counsel memo (if web-scraped or `NC`) | Legal (`LEG-001`) + Owner (`AI-002`) | `BLOCKED_BY_OWNER_DECISION` |
| 3 | **Provenance** | Complete record of publisher, date, geography, season, crop, capture environment, lab vs field | `datasets` row + provenance markdown card | Researcher | `NOT_VERIFIED` |
| 4 | **Annotation quality** | Documented annotator credentials, dual-review sample audit, inter-rater kappa, ambiguous exclusion log | Adjudication log + kappa score | Agronomist (`AI-004`) | `NOT_VERIFIED` |
| 5 | **Duplicate detection** | Exact SHA-256 deduplication (`ml/datasets/splitting.py`) **plus** perceptual near-duplicate check (dHash/pHash/embedding) | Deduplication report (dropped count & pairs) | Researcher | `PARTIALLY_VERIFIED` *(exact SHA-256 added in B8; pHash pending)* |
| 6 | **Leakage prevention** | Strict `FARM_GROUPED`, `GEO_GROUPED`, `SESSION_GROUPED`, or `PLANT_GROUPED` split (zero random split; zero `is_simulated=True`) | `SplitManifest` + `manifest_hash_sha256` | Independent Evaluator | `VERIFIED` *(harness code)* |
| 7 | **Geographic representativeness** | Explicit agro-ecological zone, cultivar, and Nigerian smallholder field representation recorded (domain shift disclosed) | Zone/state coverage table | Agronomist (`AI-004`) | `NOT_VERIFIED` |
| 8 | **Class imbalance** | Per-class support counts, minority-class floor check, imbalance handling plan (avoiding synthetic test oversampling) | `class_distribution` JSON | Researcher | `NOT_VERIFIED` |
| 9 | **Image quality** | Safe magic-byte/format validation (`JPEG`/`PNG`/`WEBP` only; no TIFF), pixel limits, blur/brightness audit | `quality.py` batch audit report | Technical Team | `VERIFIED` *(code)* |
| 10 | **Privacy** | EXIF/GPS/XMP stripped (`media.py`), faces/plates blurred or excluded, consent opt-in verified for human-collected images | Privacy audit + `LEG-002` consent linkage | Privacy Reviewer (`LEG-001`) | `BLOCKED_BY_OWNER_DECISION` |
| 11 | **Dataset versioning** | Immutable version tag, SHA-256 manifest, read-only private storage location (`INF-001`), rollback history | `dataset_versions` DB record | Technical Team | `VERIFIED` *(schema)* |
| 12 | **Reproducibility** | Deterministic split seed, exact preprocessing code commit SHA, documented exclusions, zero undocumented manual edits | Git commit SHA + reproducible manifest rebuild | Independent Evaluator | `VERIFIED` *(code)* |

---

## 4. Storage & Budget Readiness Note

- Local workstation free disk (`~2.80 GiB` on `C:`) and zero CUDA hardware prohibit downloading large image archives or training locally.
- Dataset storage & acquisition depend on **`INF-001`**, **`AI-002`**, **`AI-003`**, and **`LEG-001`/`LEG-002`** — all remain **`PENDING_OWNER_DECISION`**.
