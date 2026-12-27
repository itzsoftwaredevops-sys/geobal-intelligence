# GEOBAL INTELLIGENCE — API & Cross-Application Integration (`27I`)

## Typed Shared Client (`packages/shared-types/src/apiClient.ts`)

- `InMemorySessionStore`: bearer credentials remain in closure memory only (zero `localStorage`, `sessionStorage`, or cookie writes).
- `GeobalApiError`: normalizes FastAPI `{ error: { code, message, request_id } }` and `{ detail }` plus `Retry-After`.
- `validateApiBaseUrl()`: enforces `http://`/`https://` and blocks direct browser calls to private CropVision (`:8001` or `/v1/infer`).
- Bounded automatic retries (`<= 2`) apply strictly to idempotent `GET` requests; `POST`/`PATCH`/`DELETE` mutations are never automatically retried.
- Static verification (`productRoutesAndHonesty.test.ts`) confirms zero `X-CropVision-Service-Token`, `CROPVISION_SERVICE_TOKEN`, or `localStorage`/`sessionStorage` token writes across frontend source trees.

## Preserved Trust Boundary

`Frontend Apps -> GeobalApiClient -> Authorized FastAPI API (RBAC/Tenant/Quota) -> Private CropVision/Postgres/Redis/Storage`.
API standalone config boundary remains intact (`ml_attempts=0`, `43` tables, Alembic head `20261226_0003`).
