# Phase 29 — Product Acceptance

**Runner:** `scripts/verify_phase28_browser_acceptance.mjs` (headless Chrome CDP + synthetic loopback API)  
**Test Mode:** `HEADLESS_CHROME_CDP_WITH_SYNTHETIC_LOOPBACK_API`  
**Upload Scope Qualification (Mandatory):** `LOCAL_CLIENT_VALIDATION_COMPRESSION_AND_OFFLINE_QUEUE_ONLY_API_MULTIPART_VERIFIED_SEPARATELY`

---

## 1. Automated Browser Acceptance Matrix (`BROWSER-01`–`BROWSER-15`)

| Scenario ID | App / Route | Assertion | Historical / Phase 29 Status |
| --- | --- | --- | --- |
| `BROWSER-01_farmer_routes` | `farmer-web` `/`, `/farms`, `/scan`, `/advisor`, `/more` | All 5 routes render cleanly with Navigation Timing recorded | Historical `PASS` (re-verify in Phase 29 CI) |
| `BROWSER-02_synthetic_auth_memory_only` | `farmer-web` `/more` | Valid Account A sign-in; zero tokens in `localStorage`, `sessionStorage`, or cookies | Historical `PASS` |
| `BROWSER-03_farmer_farms_contract` | `farmer-web` `/farms` | In-memory session persists across SPA navigation and renders authorized farm | Historical `PASS` |
| `BROWSER-04_offline_queue` | `farmer-web` `/farms` | Queues owner-bound field draft locally | Historical `PASS` |
| `BROWSER-05_not_trained_scan` | `farmer-web` `/scan` | Displays honest `NOT_TRAINED` default state | Historical `PASS` |
| `BROWSER-06_operations_authorized_workflow` | `operations-dashboard` `/`, `/surveillance`, `/monitoring`, `/reports` | Authenticated review queue loads and secondary routes render | Historical `PASS` |
| `BROWSER-07_unauthorized_handling` | `farmer-web` `/more` | Invalid login displays unauthorized error cleanly | Historical `PASS` |
| `BROWSER-08_account_switch_isolation` | `farmer-web` `/more` | Sign out A → sign in B → Sync Now skips A's draft untouched | Historical `PASS` |
| `BROWSER-09_loading_empty_error_states` | `operations-dashboard` `/` | Empty, loading, error, and demo states render honestly | Historical `PASS` |
| `BROWSER-10_offline_toggle_recovery` | `farmer-web` `/more` | Offline banner activates and recovers cleanly | Historical `PASS` |
| `BROWSER-11_keyboard_focus_and_labels` | `farmer-web` `/more` | Focusable interactive controls ≥ 3 and 0 unlabeled inputs | Historical `PASS` |
| `BROWSER-12_command_and_research_routes` | `institutional-console` `/`, `research-workspace` `/`, `/datasets`, `/evaluation` | Routes render without stale Phase 5/8/12 copy | Historical `PASS` |
| **`BROWSER-13_farmer_scan_image_upload`** *(New)* | `farmer-web` `/scan` | Rejects `synthetic_bad.svg` (`Unsupported image format`); accepts `synthetic_leaf.png` → shows `Selected: synthetic_leaf.png`, `Saved locally`, and `img[alt="Selected crop leaf preview"]` data URL | **Added in Phase 29 — pending CI** |
| **`BROWSER-14_operations_authorized_review_submit`** *(New)* | `operations-dashboard` `/surveillance` | Authorized `user-a` signs in and submits `CONFIRM` → mock returns `201`, UI shows `Persisted review decision: CONFIRM`, `reviews_submitted === 1` | **Added in Phase 29 — pending CI** |
| **`BROWSER-15_operations_unauthorized_review_rejected`** *(New)* | `operations-dashboard` `/surveillance` | Unauthorized `user-b` signs in and attempts `CONFIRM` → mock returns `403`, UI displays `Forbidden` alert, `reviews_submitted` remains `1` | **Added in Phase 29 — pending CI** |

## 2. Scope Honesty & Known Limitations

- **`BROWSER-13` does NOT execute a live multipart HTTP upload to `POST /api/v1/crop-health/observations/{id}/images`.** It verifies browser-side MIME validation, Canvas compression, preview rendering, and local offline queue persistence only. Server-side 7-step magic-byte validation, Pillow sanitization, EXIF stripping, and storage persistence are verified separately in backend `pytest`.
- Automated focus/label checks (`BROWSER-11`) and Vitest contrast tests do **not** constitute full WCAG 2.1 AA certification or manual assistive-technology testing.
- Localized `en`/`ha`/`yo`/`ig`/`fr` dictionaries pass automated parity tests, **not** native-speaker agronomic/linguistic approval.
- Zero physical Android/iOS devices or real farmer field sessions were executed (`PILOT-001`, `PILOT-002` open).
