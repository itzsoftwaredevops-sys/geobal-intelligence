# UX & Design System Specification

**Product:** GEOBAL INTELLIGENCE
**Version:** 0.1.0 (Phase 0 Baseline)
**Implementation Target:** Phase 1 (`packages/design-system`, `packages/ui`)
**Last Updated:** 2026-12-22

---

## 1. Brand Personality & Design Direction

GEOBAL INTELLIGENCE must look and feel like an authoritative, funded, globally deployable agricultural intelligence platform — **not** a generic admin template, student project, or decorative AI mockup.

Brand attributes: **Intelligent · Trustworthy · Scientific · Agricultural · Global · Accessible · Modern.**

Key anti-patterns explicitly banned:
- Excessive neon/rainbow gradients or purely decorative animations.
- Cluttered unrelated KPI cards with fabricated numbers.
- Low-contrast gray-on-gray text or tiny touch targets on mobile.
- Ambiguous visual cues that make AI guesses or simulated data look like verified facts.

---

## 2. Color System & Semantic Tokens

### 2.1 Core Brand Palette

| Token Name | Hex | Role |
| --- | --- | --- |
| `--color-forest-950` | `#10291F` | Deep Forest Green — primary brand anchor, sidebar/navigation dark surface, dark-mode canvas accent. |
| `--color-primary-700` | `#1E6B45` | Primary Green — primary actions, active navigation, healthy vegetation accents. |
| `--color-harvest-500` | `#45A56B` | Harvest Green — secondary positive indicators, progress states, chart series 1. |
| `--color-gold-500` | `#D6A84B` | Harvest Gold — warning/attention states, harvest highlights, premium accent, chart series 2. |
| `--color-canvas-warm` | `#F7F8F3` | Warm Background — light-mode page canvas, reducing harsh glare outdoors. |
| `--color-surface-white` | `#FFFFFF` | Light-mode elevated card/panel surface. |
| `--color-ink-900` | `#18251D` | Dark Text — primary typography in light mode. |
| `--color-ink-500` | `#69766D` | Secondary Text — labels, metadata, helper copy. |

### 2.2 Semantic Status & Light/Dark Mode Mapping

| Semantic Token | Light Mode | Dark Mode | Usage |
| --- | --- | --- | --- |
| `--bg-canvas` | `#F7F8F3` | `#0B1510` | Application backdrop |
| `--bg-surface` | `#FFFFFF` | `#10291F` | Cards, panels, drawers |
| `--bg-surface-elevated` | `#FFFFFF` | `#163629` | Modals, popovers, dropdowns |
| `--bg-subtle` | `#EDF0E8` | `#132E22` | Subtle badge/pill and secondary panel surface |
| `--border-subtle` | `#D5DCD3` | `#254B3A` | Structural dividers & card outlines |
| `--text-primary` | `#18251D` | `#F2F5F1` | Headings & primary body |
| `--text-secondary` | `#56635A` | `#A7B8AC` | Metadata & captions (WCAG AA ≥ 4.5:1 verified) |
| `--brand-primary` | `#1E6B45` | `#45A56B` | Primary CTAs & active indicators |
| `--brand-primary-fg` | `#FFFFFF` | `#0B1510` | Foreground on primary CTAs |
| `--brand-accent` | `#D6A84B` | `#E2B963` | Harvest highlight & attention accent |
| `--brand-accent-fg` | `#10291F` | `#10291F` | Foreground on accent surfaces |
| `--status-healthy` | `#1E6B45` | `#5CC483` | Healthy crop / synced / verified |
| `--status-warning` | `#8A5E0B` | `#E2B963` | Uncertain AI / moderate risk / stale offline cache |
| `--status-danger` | `#B43C2E` | `#F08A7D` | High pest/disease alert / validation error / failed sync |
| `--status-info` | `#1F5B70` | `#7CC0DB` | Satellite metadata / informational callouts |
| `--status-simulated` | `#5F4391` | `#C7B2EB` | Persistent badge for `is_simulated = true` demo records |

> **Contrast Gate (Verified Phase 1):** Raw brand tokens (`#10291F`, `#1E6B45`, `#45A56B`, `#D6A84B`, `#F7F8F3`, `#FFFFFF`, `#18251D`, `#69766D`) are preserved in `packages/design-system/src/tokens.ts`. Semantic text/status tokens were refined for WCAG 2.1 AA (≥ 4.5:1 across `bg-canvas`, `bg-surface`, `bg-surface-elevated`, and `bg-subtle`) and automatically verified in both light and dark modes by `packages/design-system/src/__tests__/contrast.test.ts`.

---

## 3. Typography, Spacing & Motion

### 3.1 Typography
- **Primary UI Font:** `Inter` (variable font, strong legibility on Android WebViews and Latin-extended diacritics for Yoruba/Igbo/Hausa/French).
- **Display / Headings Option:** `Manrope` for institutional dashboards and KPI numerals (`font-variant-numeric: tabular-nums`).
- **Monospace:** System monospace stack for UUIDs, coordinates, model version hashes, and API error `request_id`s.
- **Scale:**
  - `xs`: `12px / 1.4` (badges, axis ticks — never critical body text)
  - `sm`: `14px / 1.5` (table cells, metadata)
  - `base`: `16px / 1.55` (body copy, mobile form inputs — avoids iOS zoom)
  - `lg`: `18px / 1.45` (card titles)
  - `xl`: `22px / 1.3` (section titles)
  - `2xl`: `28px / 1.2` (page headers)
  - `3xl`: `36px / 1.15` (hero KPI figures on Command Console)

### 3.2 Spacing, Shape & Elevation
- **Grid:** 4 px base unit (`4, 8, 12, 16, 24, 32, 48, 64`).
- **Radius:** `6px` inputs/badges, `10px` cards, `14px` modals/sheets, `9999px` status pills.
- **Borders & Shadows:** Prefer crisp `1px` `--border-subtle` hairlines over heavy drop shadows; reserve subtle elevation for sticky headers, drawers, and map floating controls.
- **Motion:** Functional micro-transitions only (`150–220ms ease-out`); respect `prefers-reduced-motion`.

---

## 4. Application Information Architecture

### 4.1 GEOBAL FARMER (Mobile-First PWA, 360px+)
- **Bottom Tab Navigation (max 5 items, ≥ 48×48 px touch targets):**
  1. `Home` — Active crop status, weather summary, alerts, offline sync badge.
  2. `Farms` — Farms, fields, polygons/coordinates, crop cycles, activities.
  3. `Scan` — Central elevated action for CropVision camera/upload with image quality checklist.
  4. `Advisor` — AgroAdvisor chat + offline curated crop library + voice toggle (where supported).
  5. `More` — History, crop calendar, notifications, language selector (`en`/`ha`/`yo`/`ig`/`fr`), profile/sync queue.
- **Low-Bandwidth & Low-Literacy Considerations:** Clear iconography paired with plain-language labels, automatic client-side image compression preview before upload, step-by-step camera framing guide, explicit retry controls.

### 4.2 GEOBAL OPERATIONS (Cooperative & Agronomist Workspace)
- **Collapsible Sidebar Navigation:** Overview, Farmers, Farms & Fields, Surveillance Queue (Expert Review), Plant Health, Pest Risk, Climate, Satellite (GeoAgro), Reports & Exports, Organization Settings.
- **Core Workflow:** Fast split-pane review interface allowing agronomists to inspect uploaded crop photos, image quality score, AI screening output (or `NOT_TRAINED`), linked weather/NDVI context, and record confirmed/reclassified `expert_reviews`.

### 4.3 GEOBAL COMMAND (Geospatial Intelligence Console)
- **Layout:** Full-bleed MapLibre GL JS interactive canvas with collapsible left filter rail (country, region, crop, time window, data provenance class: `OBSERVED` / `MODEL_ESTIMATE` / `FORECAST` / `SIMULATED`) and right contextual analytics drawer.
- **Mandatory Banner:** Displays exact aggregation threshold (e.g., minimum k-anonymity cell size) and non-dismissible `SIMULATED DATA` ribbon whenever demo fixtures are active.

### 4.4 GEOBAL RESEARCH (ML & Data Science Workspace)
- **Sections:** Datasets & Provenance (with license status badges), Annotation Workbench, Training Experiments, Model Registry (version lineage & lifecycle stage), Evaluation Reports (confusion matrix, precision/recall/Macro F1, calibration plot, external validation), Deployment History.

---

## 5. Mandatory UI States (All Dashboards & Views)

Every data-driven screen must explicitly design and implement:

1. **Loading State:** Layout-matched skeleton placeholders (no abrupt full-screen flicker).
2. **Empty State:** Actionable explanation and primary CTA (e.g., "Register your first field").
3. **Error State:** Human-readable message, retry button, and collapsible `request_id` for support.
4. **Offline / Stale Data State:** Amber banner displaying `Offline — showing data last updated <timestamp>` on weather, satellite, and farm views. Never imply stale data is live.
5. **Uncertain / Unavailable AI State:** Distinct banners for `NOT_TRAINED`, `MODEL_UNAVAILABLE`, and `UNCERTAIN_HUMAN_REVIEW_REQUIRED` — directing users to human agronomist review rather than displaying a fake confidence bar.
6. **Simulated Data State:** Purple/neutral `SIMULATED` pill tag on every synthetic chart, table row, map layer, and export.
7. **NDVI Disclaimer:** Persistent inline helper note on GeoAgro charts clarifying that vegetation anomalies do not independently confirm crop disease.

---

## 6. Responsive Viewport Verification Targets (Phases 1+)

- `360 × 740` (compact Android smartphone — primary Farmer PWA target)
- `390 × 844` (modern smartphone)
- `768 × 1024` (tablet / field extension device)
- `1280 × 720` (laptop)
- `1440 × 900` (desktop Operations / Command / Research consoles)
