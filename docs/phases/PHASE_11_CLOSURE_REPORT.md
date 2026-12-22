# Phase 11 Closure Report — AgroAdvisor Hybrid Advisory, Offline Knowledge Base & Safety Guardrails

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 11 — AgroAdvisor (`v0.8.0-beta.1` target)
**Date:** 2026-12-22
**Branch:** `main` (local commit only; `origin/main` configured — no push, tag, release, or deployment performed)
**Verdict:** **CONDITIONALLY VERIFIED** *(all local `ruff`, `mypy` across 67 source files, **71/71 `pytest`** including safety red-team tests, static security scan across 107 Python files, and Phase 1 regression **10/10 `pnpm test`** passed; zero schema migrations and zero new dependencies; default LLM remains honest `NOT_CONFIGURED`; draft multilingual KB pending NARS review and live PostgreSQL/PostGIS/Redis/MinIO containers remain pending)*

---

## 1. Phase 11 Deliverables

Implemented **Engine 07 — AgroAdvisor** strictly inside the modular monolith (`services/api/`), reusing existing Alembic migration `20261222_0001` tables (`advisory_sessions`, `recommendations`, `alerts`, `notifications`, `audit_logs`, plus read-only context across farm/crop/diagnosis/weather/satellite/pest-risk tables) with **zero schema migrations**, **zero new packages**, and **zero premature microservices**.

- **Configuration & Shared Enums (`services/api/app/core/config.py`, `schemas.py`, `.env.example`):**
  - Added optional `ADVISOR_LLM_API_URL`, `ADVISOR_LLM_API_KEY`, `ADVISOR_LLM_MODEL`, `ADVISOR_LLM_TIMEOUT_SECONDS` (`0.5–30.0`), and `ADVISOR_MAX_MESSAGES_PER_SESSION` (`10–500`).
  - Added `AdvisorInputMode` (`TEXT`, `VOICE_TRANSCRIPT`) and `AdvisorLlmStatus` (`NOT_CONFIGURED`, `USED_SAFETY_VERIFIED`, `FALLBACK_UNAVAILABLE`, `FALLBACK_SAFETY_BLOCKED`).
  - Updated `ApiMetaResponse.phase` to `"Phase 11 — AgroAdvisor"`.
- **Pluggable LLM Explanation Adapter (`services/api/app/adapters/advisor_llm.py`):**
  - `AdvisorExplanationAdapter` protocol.
  - `RuleGroundedOnlyAdapter`: honest default (`is_configured=False`, returns `NOT_CONFIGURED`).
  - `OpenAICompatibleExplanationAdapter`: sends only de-identified grounded agronomic facts & strict safety prompt; returns `FALLBACK_UNAVAILABLE` cleanly on HTTP/timeout/malformed-payload errors.
- **Hybrid AgroAdvisor Domain Engine (`services/api/app/services/agro_advisor.py`):**
  - Curated 12-article multilingual offline knowledge base (`geobal-kb-2026.12-draft`) across Maize, Rice, Sorghum, and cross-crop topics (`PEST_IPM`, `DISEASE_SCOUTING`, `NUTRIENT_SOIL`, `WEATHER_CLIMATE`, `CROP_GROWTH`, `POST_HARVEST`, `SAFETY_GOVERNANCE`, `SATELLITE_INTERPRETATION`) with complete `en`, `ha`, `yo`, `ig`, and `fr` titles, summaries, and voice scripts (`DRAFT_PENDING_NARS_VALIDATION`, zero dosages, zero banned chemicals).
  - Deterministic `normalize_advisor_locale()`, `search_knowledge_base()`, and `build_offline_knowledge_pack()` emitting canonical JSON SHA-256 integrity hash (`content_sha256`) and per-locale `voice_capabilities`.
  - Two-stage safety guardrails (`inspect_user_prompt_safety()`, `validate_advisory_output_safety()`) extending Phase 6 `BANNED_HAZARDOUS_SUBSTANCES` with Rotterdam/Stockholm POPs, chemical dosage refusal, unsafe practice blocks (double-dose, mixing, no PPE, container reuse), and unconfirmed diagnosis claim blocking.
  - 5-layer hybrid pipeline (`generate_advisory_turn()`, `generate_contextual_recommendations()`) synthesizing real persisted multi-engine context (excluding cloud-masked `scl_quality_passed=False` scenes) with strict post-generation filtering of optional LLM text (`FALLBACK_SAFETY_BLOCKED` + `LLM_OUTPUT_BLOCKED_BY_SAFETY_GUARDRAIL`).
- **AgroAdvisor API Router (`services/api/app/api/schemas_advisor.py`, `advisor.py`, `main.py`):**
  - `GET /api/v1/advisor/knowledge-base` (`Accept-Language` & explicit locale support).
  - `GET /api/v1/advisor/knowledge-base/offline-pack` (`ETag` set to `content_sha256`, `Cache-Control: private, max-age=3600`).
  - `POST /api/v1/advisor/sessions` (`201 Created`, org & optional farm scope, `audit_logs`).
  - `GET /api/v1/advisor/sessions` (paginated; owner-scoped by default, org triage roles may query `organization_id` and `escalated_only=true`; cross-tenant returns `404`).
  - `GET /api/v1/advisor/sessions/{session_id}` (owner, org triage role, or `GLOBAL_ADMIN`; cross-tenant returns `404`).
  - `POST /api/v1/advisor/sessions/{session_id}/messages` (owner/`GLOBAL_ADMIN`, `VOICE_TRANSCRIPT` & `Idempotency-Key` replay returning `200`, session message limit, fresh JSON list reassignment for SQLAlchemy dirty tracking, optional `save_recommendation=true`, `audit_logs`).
  - `POST /api/v1/advisor/sessions/{session_id}/escalate` (sets `escalated_to_expert=True`, creates org-scoped `Alert(category="ADVISORY_ESCALATION")` and `Notification` rows for active `AGRONOMIST`, `EXTENSION_OFFICER`, and `ORGANIZATION_ADMIN` members, `audit_logs`).
  - `POST /api/v1/advisor/recommendations/contextual` (multi-engine synthesis with optional `persist=true` & `audit_logs`).
- **Test Suites:**
  - `services/api/tests/test_agro_advisor_service.py` — 5 unit & red-team tests (KB safety & 5-locale completeness, offline pack SHA-256 determinism, banned chemical / dosage / text-diagnosis / poisoned-LLM / safe-LLM / unavailable-LLM tests, `OpenAICompatibleExplanationAdapter` with `MockTransport`, contextual recommendations with missing weather & non-diagnostic NDVI).
  - `services/api/tests/test_agro_advisor_api.py` — end-to-end API test covering `Accept-Language`, offline pack `ETag`, `VOICE_TRANSCRIPT`, `Idempotency-Key` replay, cloudy scene exclusion, `save_recommendation`, red-team dosage refusal persisted in `safety_interventions`, escalation alerts/notifications, agronomist triage, contextual persistence, `audit_logs`, and strict `404` cross-tenant IDOR isolation.

---

## 2. Verification Evidence

| Check | Exit Code | Result |
| --- | --- | --- |
| `ruff check app tests` (in `services/api`) | `0` | `All checks passed!` |
| `mypy app` (in `services/api`) | `0` | `Success: no issues found in 67 source files` |
| `pytest -q tests` (in `services/api`) | `0` | **71 passed, 39 warnings in 48.36s** |
| Static security scan (`services/`, `ml/`, 107 `.py` files) | `0` | `SECURITY_HITS=0` |
| Phase 1 regression (`pnpm test`) | `0` | **3/3 test files, 10/10 tests passed** |

### Issues Found & Resolved During Verification
1. `advisor.py` import order (`I001`) + 2 `E501` wraps + `idx_obj.mean_val is not None` narrowing (`mypy`).
2. `agro_advisor.py` 3 `E501` wraps.
3. `test_agro_advisor_service.py` assertion checked `weather_rec.body` instead of `weather_rec.title` for `"unavailable"`.
4. After fixes, `ruff`, `mypy`, and all **71/71 `pytest`** tests passed.

---

## 3. Scientific Honesty & Environment Disclosures

- **No External LLM Active:** Default runtime uses `RuleGroundedOnlyAdapter` (`llm_used=False`, `llm_status="NOT_CONFIGURED"`). Rule output is never disguised as LLM reasoning.
- **Draft Knowledge Base:** All 12 articles carry `DRAFT_PENDING_NARS_VALIDATION`; full localized technical bodies (`ha`/`yo`/`ig`/`fr`) remain draft English framing pending agronomic review and translation sign-off.
- **Not Verified Locally:**
  - Live PostgreSQL/PostGIS, Redis, MinIO, Docker Compose runtime, and live OpenAI-compatible LLM endpoint remain pending container/CI/provider credentials.
  - Pre-existing warnings (39): Starlette `httpx2` testclient deprecation, Alembic `path_separator` (now 34 across tests including new `test_agro_advisor_api`), Pillow 12 `Image.getdata()` (`media.py:105`), Starlette `HTTP_422_UNPROCESSABLE_ENTITY`.
  - Carried-forward open items: Phase 1 live Chrome viewport check (`360×740`, `1280×720`), `SEC-P1-01` (`next > postcss <= 8.5.22`), live Open-Meteo smoke check, Copernicus/WaPOR credentials & Python 3.12 GDAL/Rasterio container runtime, Phase 14 atomic Redis rate limiter (`INCR` + `EXPIRE`), draft Apache-2.0 `LICENSE` & `SECURITY.md` mailbox owner confirmations.

---

## 4. Disk Space Telemetry (`C:\`)

- Start of Phase 11: **`3.232 GB` free**
- After verification suite: **`3.14 GB` free** (zero new packages installed)