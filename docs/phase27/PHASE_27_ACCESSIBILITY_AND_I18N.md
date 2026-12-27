# GEOBAL INTELLIGENCE — Phase 27 Accessibility & I18N (`27F`)

## Accessibility Improvements & Honest Scope

- Added `role="group"`, `aria-label`, `aria-pressed`, `aria-live="polite"`, and `aria-describedby` semantics on CropVision status controls (`/scan`), Operations view toggles (`/`), Surveillance queue items (`/surveillance`), and disabled report exports (`/reports`).
- Existing `packages/ui/src/__tests__/a11yAudit.test.tsx` and `packages/design-system/src/__tests__/contrast.test.ts` remain green.
- **Honest Caveat:** Formal WCAG 2.1 AA conformance and assistive-technology testing with real screen readers / real participants are **NOT** established by automated jsdom checks.

## Localization (`packages/localization/src/index.tsx`)

- Added `resolveLocale()` with deterministic fallback to `"en"` on unsupported, blank, or invalid inputs.
- Added locale-aware `formatDate()` and `formatNumber()` using `Intl` with safe fallbacks.
- Added `TRANSLATION_REVIEW_STATUS`:
  - `en`: `AUTHORED_PRIMARY`
  - `ha`, `yo`, `ig`, `fr`: `UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW`
- Key parity across all 5 locales verified in `localization.test.ts`. No professional translation validation is claimed.
