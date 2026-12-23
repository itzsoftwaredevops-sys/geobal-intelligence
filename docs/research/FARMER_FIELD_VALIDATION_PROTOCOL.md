# Farmer Field-Validation Protocol (Phase 15 Pilot)

**Product:** GEOBAL INTELLIGENCE
**Version:** 0.9.0-rc.1 preparation
**Status:** Protocol Template — **0 pilot farmers enrolled; 0 field metrics recorded yet.**
**Last Updated:** 2026-12-23

---

## 1. Purpose & Honesty Principle

This protocol governs real-world controlled pilot validation with smallholder farmers, extension officers, and agronomists. **No field-validation outcomes exist yet**; tables below are blank templates to be populated strictly from consented pilot evidence.

---

## 2. Informed Consent & Privacy Protection (`en` / `ha` / `yo` / `ig` / `fr`)

Before onboarding any pilot farm:
1. Deliver plain-language localized consent covering: (a) farm/field observation storage, (b) extension/agronomist case sharing within the partner cooperative, and (c) optional separate opt-in for de-identified ML research dataset inclusion.
2. Record consent withdrawal rights (`DELETE /api/v1/users/me` erasure + `GET /api/v1/users/me/export` portability).
3. Clearly communicate that **CropVision AI is `NOT_TRAINED`** during initial pilot (or shadow-only if a candidate exists) and that all disease confirmations require a qualified agronomist.

---

## 3. Data Quality & Usability Metrics Template

| Metric | Target Threshold (Pilot) | Measured Value | Notes / Evidence |
| --- | --- | --- | --- |
| Task completion: Register farm & field (360px Android) | `>= 85%` without facilitator intervention | *Pending pilot* | Record time-on-task & drop-off points |
| Photo capture passing quality gate (`PASSED`) | `>= 75%` first-attempt daylight photos | *Pending pilot* | Track blur/dark/glare failures |
| Client-side JPEG compression savings | `>= 50%` byte reduction on typical camera photos | *Pending pilot* | Original vs compressed KB |
| Offline queue sync success rate (intermittent 2G/3G) | `>= 98%` zero-duplicate sync (`Idempotency-Key`) | *Pending pilot* | Audit `409` conflict frequency |
| Language comprehension (`en`/`ha`/`yo`/`ig`/`fr`) | `>= 4.0 / 5.0` clarity rating | *Pending pilot* | Include NARS reviewer feedback |
| Stale weather comprehension | `>= 90%` correctly identify offline weather is NOT live | *Pending pilot* | Verify `OfflineStaleBanner` visibility |

---

## 4. Field Image Collection Rules for Future CropVision Training

- Collect paired metadata: crop code, growth stage, daylight condition, agro-ecological zone, anonymized `farm_group_id` (for leak-free farm-grouped splits), and independent agronomist label.
- Strip EXIF/GPS prior to research export (`media.py` `Image.frombytes` pipeline).
- Never mix `is_simulated=true` demo images into real validation or training splits.
