# Agricultural Expert & NARS Validation Checklist

**Product:** GEOBAL INTELLIGENCE
**Version:** 0.9.0-rc.1 preparation
**Status:** Pending Qualified Agronomist / NARS Review
**Last Updated:** 2026-12-23

---

## 1. Purpose

Multiple GEOBAL engines ship with conservative **draft** agronomic baselines clearly marked `DRAFT_PENDING_NARS_VALIDATION`. Before entering **Tier B (Public Beta)** or removing draft disclaimers, qualified agronomists (e.g., NARS, IITA, AfricaRice, ICRISAT specialists) must review and sign off on each item below.

---

## 2. Sign-Off Matrix

| Domain / Artifact | Source File(s) | Current Status | Reviewer Name / Org | Date | Decision |
| --- | --- | --- | --- | --- | --- |
| **Maize / Rice / Sorghum Draft Calendars (`NG`)** | `services/api/app/db/seed.py` | `DRAFT` | *Pending* | *Pending* | `[ ] Approve / [ ] Revise` |
| **Draft Active-Stage Height Envelopes** | `services/api/app/services/crop_growth.py` | `DRAFT` | *Pending* | *Pending* | `[ ] Approve / [ ] Revise` |
| **Nutrient-Deficiency Candidate Indicators (5)** | `services/api/app/services/plant_health.py` | `DRAFT` | *Pending* | *Pending* | `[ ] Approve / [ ] Revise` |
| **6-Pest Heuristic Catalog & Weights (`pestrisk-heuristic-v1.0`)** | `services/api/app/services/pest_risk.py` | `DRAFT` | *Pending* | *Pending* | `[ ] Approve / [ ] Revise` |
| **12 Offline Knowledge Base Articles (`en` technical bodies)** | `services/api/app/services/agro_advisor.py` | `DRAFT` | *Pending* | *Pending* | `[ ] Approve / [ ] Revise` |
| **Localized Translations (`ha`, `yo`, `ig`, `fr` full bodies & voice)** | `agro_advisor.py`, `defaultOfflinePack.ts` | `DRAFT FRAMING` | *Pending* | *Pending* | `[ ] Approve / [ ] Revise` |
| **Banned Chemical & Dosage Refusal Rules (WHO Class Ia/Ib + POPs)** | `plant_health.py`, `agro_advisor.py` | `ACTIVE (Conservative)` | *Pending* | *Pending* | `[ ] Approve / [ ] Expand` |
| **FoodSecurity Composite Weights (`foodsecurity-composite-v1.0`)** | `services/api/app/services/food_security.py` | `HEURISTIC DRAFT` | *Pending* | *Pending* | `[ ] Approve / [ ] Revise` |

---

## 3. Mandatory Safety Verification Questions for Reviewers

1. Does any draft article imply an unverified pesticide dosage or chemical mixing recipe? *(Expected: **No**.)*
2. Are country-specific banned/restricted substances absent from all guidance? *(Expected: **Yes**.)*
3. Does every non-confirmed diagnosis, NDVI anomaly, and pest-risk score clearly distinguish itself from an expert-confirmed diagnosis? *(Expected: **Yes**.)*
4. Are cultural/IPM steps regionally appropriate and accessible for smallholder growers? *(Verify per country/agro-ecological zone.)*
