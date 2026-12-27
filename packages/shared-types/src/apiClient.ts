import type { CropVisionStatus } from "./index";

export interface GeobalSessionState {
  accessToken: string | null;
  expiresAtMs: number | null;
}

/**
 * Holds bearer credentials strictly in closure memory (never localStorage,
 * sessionStorage, or readable cookies) to minimize XSS/offline persistence risk.
 */
export class InMemorySessionStore {
  private token: string | null = null;
  private expiresAtMs: number | null = null;

  setSession(accessToken: string, expiresInSeconds?: number): void {
    if (!accessToken || !accessToken.trim()) {
      throw new Error("Access token must be a non-empty string.");
    }
    this.token = accessToken.trim();
    this.expiresAtMs =
      typeof expiresInSeconds === "number" && Number.isFinite(expiresInSeconds) && expiresInSeconds > 0
        ? Date.now() + expiresInSeconds * 1000
        : null;
  }

  getToken(): string | null {
    if (this.token !== null && this.expiresAtMs !== null && Date.now() >= this.expiresAtMs) {
      this.clear();
      return null;
    }
    return this.token;
  }

  getState(): GeobalSessionState {
    const activeToken = this.getToken();
    return { accessToken: activeToken, expiresAtMs: this.expiresAtMs };
  }

  isAuthenticated(): boolean {
    return this.getToken() !== null;
  }

  clear(): void {
    this.token = null;
    this.expiresAtMs = null;
  }
}

export class GeobalApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string | null;
  readonly retryAfterSeconds: number | null;

  constructor(input: {
    status: number;
    code: string;
    message: string;
    requestId?: string | null;
    retryAfterSeconds?: number | null;
  }) {
    super(input.message);
    this.name = "GeobalApiError";
    this.status = input.status;
    this.code = input.code;
    this.requestId = input.requestId ?? null;
    this.retryAfterSeconds = input.retryAfterSeconds ?? null;
  }
}

export interface GeoValidationResult {
  valid: boolean;
  reason?: string;
}

export const MAX_GEOJSON_VERTICES = 500;

export function validateCoordinates(lon: number, lat: number): GeoValidationResult {
  if (typeof lon !== "number" || typeof lat !== "number" || !Number.isFinite(lon) || !Number.isFinite(lat)) {
    return { valid: false, reason: "Coordinates must be finite numbers in [longitude, latitude] order." };
  }
  if (lon < -180 || lon > 180) {
    return { valid: false, reason: "Longitude must be between -180 and 180 degrees." };
  }
  if (lat < -90 || lat > 90) {
    return { valid: false, reason: "Latitude must be between -90 and 90 degrees." };
  }
  return { valid: true };
}

export function validateGeoJsonGeometry(geometry: unknown): GeoValidationResult {
  if (!geometry || typeof geometry !== "object" || Array.isArray(geometry)) {
    return { valid: false, reason: "Geometry must be a valid GeoJSON object." };
  }
  const obj = geometry as Record<string, unknown>;
  const type = obj.type;
  const coords = obj.coordinates;

  if (type === "Point") {
    if (!Array.isArray(coords) || coords.length !== 2) {
      return { valid: false, reason: "Point coordinates must be a [longitude, latitude] pair." };
    }
    return validateCoordinates(Number(coords[0]), Number(coords[1]));
  }

  if (type === "Polygon") {
    if (!Array.isArray(coords) || coords.length === 0) {
      return { valid: false, reason: "Polygon must contain at least one linear ring." };
    }
    let totalVertices = 0;
    for (const ring of coords) {
      if (!Array.isArray(ring) || ring.length < 4) {
        return { valid: false, reason: "Polygon ring must contain at least 4 positions." };
      }
      totalVertices += ring.length;
      if (totalVertices > MAX_GEOJSON_VERTICES) {
        return {
          valid: false,
          reason: `Polygon exceeds maximum bounded complexity (${MAX_GEOJSON_VERTICES} vertices).`
        };
      }
      for (const pos of ring) {
        if (!Array.isArray(pos) || pos.length < 2) {
          return { valid: false, reason: "Each polygon position must be [longitude, latitude]." };
        }
        const check = validateCoordinates(Number(pos[0]), Number(pos[1]));
        if (!check.valid) return check;
      }
      const first = ring[0] as unknown[];
      const last = ring[ring.length - 1] as unknown[];
      if (first[0] !== last[0] || first[1] !== last[1]) {
        return { valid: false, reason: "Polygon linear ring must be closed (first === last)." };
      }
    }
    return { valid: true };
  }

  return { valid: false, reason: `Unsupported geometry type: ${String(type)}. Allowed: Point, Polygon.` };
}

export type CropHealthUiState =
  | "ANALYSIS_UNAVAILABLE_NOT_TRAINED"
  | "SERVICE_UNAVAILABLE"
  | "RATE_LIMITED"
  | "UNCERTAIN_HUMAN_REVIEW_REQUIRED"
  | "SCREENING_RESULT_ONLY"
  | "REQUEST_FAILED";

export function classifyCropHealthState(input: {
  httpStatus?: number;
  cropVisionStatus?: CropVisionStatus | string | null;
}): CropHealthUiState {
  if (input.httpStatus === 429) return "RATE_LIMITED";
  if (input.httpStatus === 503) return "SERVICE_UNAVAILABLE";
  if (input.httpStatus !== undefined && input.httpStatus >= 400) return "REQUEST_FAILED";
  switch (input.cropVisionStatus) {
    case "NOT_TRAINED":
      return "ANALYSIS_UNAVAILABLE_NOT_TRAINED";
    case "MODEL_UNAVAILABLE":
      return "SERVICE_UNAVAILABLE";
    case "UNCERTAIN_HUMAN_REVIEW_REQUIRED":
      return "UNCERTAIN_HUMAN_REVIEW_REQUIRED";
    case "PREDICTED":
      return "SCREENING_RESULT_ONLY";
    default:
      return "SERVICE_UNAVAILABLE";
  }
}

export interface ApiClientOptions {
  baseUrl: string;
  session?: InMemorySessionStore;
  fetchImpl?: typeof fetch;
  defaultTimeoutMs?: number;
  maxGetRetries?: number;
  onSessionExpired?: () => void;
}

export interface RequestOptions {
  timeoutMs?: number;
  signal?: AbortSignal;
  idempotencyKey?: string;
  headers?: Record<string, string>;
  skipAuth?: boolean;
}

const MAX_BOUNDED_GET_RETRIES = 2;

const SENSITIVE_KEY_PATTERN =
  /(access_token|refresh_token|authorization|password|service_token|x-cropvision-service-token)/i;

/**
 * Rejects sensitive credential keys anywhere inside an offline mutation payload
 * so bearer tokens, passwords, or internal service secrets are never queued.
 */
export function assertNoSensitivePayloadKeys(payload: unknown, path = "payload"): void {
  if (!payload || typeof payload !== "object") return;
  if (Array.isArray(payload)) {
    payload.forEach((item, idx) => assertNoSensitivePayloadKeys(item, `${path}[${idx}]`));
    return;
  }
  for (const [key, value] of Object.entries(payload as Record<string, unknown>)) {
    if (SENSITIVE_KEY_PATTERN.test(key)) {
      throw new Error(`Sensitive credential key "${key}" is prohibited in ${path}.`);
    }
    assertNoSensitivePayloadKeys(value, `${path}.${key}`);
  }
}

function isLoopbackHostname(hostname: string): boolean {
  return hostname === "127.0.0.1" || hostname === "localhost" || hostname === "::1" || hostname === "[::1]";
}

/**
 * Resolves the authorized API base URL from build-time env configuration or,
 * strictly inside a browser session, an explicit loopback override for local
 * synthetic verification (never permitting external origins or CropVision).
 */
export function resolveRuntimeApiBaseUrl(envUrl?: string): string | null {
  const configured = (envUrl ?? "").trim();
  if (configured) {
    return validateApiBaseUrl(configured);
  }
  if (typeof window === "undefined") {
    return null;
  }
  const win = window as unknown as { __GEOBAL_API_URL__?: unknown };
  const candidateFromWindow =
    typeof win.__GEOBAL_API_URL__ === "string" ? win.__GEOBAL_API_URL__.trim() : "";
  const candidateFromQuery = new URLSearchParams(window.location.search).get("apiBase")?.trim() ?? "";
  const candidate = candidateFromWindow || candidateFromQuery;
  if (!candidate) {
    return null;
  }
  const validated = validateApiBaseUrl(candidate);
  const parsed = new URL(validated);
  if (!isLoopbackHostname(parsed.hostname)) {
    throw new Error("Runtime API base override is restricted to loopback hosts only.");
  }
  return validated;
}

export function validateApiBaseUrl(rawUrl: string): string {
  if (!rawUrl || typeof rawUrl !== "string") {
    throw new Error("API baseUrl must be a non-empty string.");
  }
  const trimmed = rawUrl.trim().replace(/\/+$/, "");
  let parsed: URL;
  try {
    parsed = new URL(trimmed);
  } catch {
    throw new Error("API baseUrl must be a valid HTTP(S) URL.");
  }
  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    throw new Error("API baseUrl must use http:// or https://.");
  }
  if (parsed.pathname.includes("/v1/infer") || parsed.port === "8001") {
    throw new Error(
      "Frontend clients must NOT call the private CropVision service directly (INT-07)."
    );
  }
  return trimmed;
}

function parseRetryAfter(headerValue: string | null): number | null {
  if (!headerValue) return null;
  const secs = Number(headerValue.trim());
  if (Number.isFinite(secs) && secs >= 0) {
    return Math.ceil(secs);
  }
  return null;
}

async function parseErrorResponse(res: Response): Promise<GeobalApiError> {
  const retryAfterSeconds = parseRetryAfter(res.headers.get("retry-after"));
  let code = `HTTP_${res.status}`;
  let message = `Request failed with HTTP ${res.status}.`;
  let requestId: string | null = res.headers.get("x-request-id");
  try {
    const body = (await res.json()) as Record<string, unknown>;
    const errObj = body.error;
    if (errObj && typeof errObj === "object" && !Array.isArray(errObj)) {
      const e = errObj as Record<string, unknown>;
      if (typeof e.code === "string") code = e.code;
      if (typeof e.message === "string") message = e.message;
      if (typeof e.request_id === "string") requestId = e.request_id;
    } else if (typeof body.detail === "string") {
      message = body.detail;
    }
  } catch {
    // Keep sanitized fallback message when error body is not JSON.
  }
  return new GeobalApiError({ status: res.status, code, message, requestId, retryAfterSeconds });
}

/**
 * Typed frontend API client enforcing in-memory session storage, bounded
 * timeouts, safe GET-only retries, and fail-closed error semantics.
 */
export class GeobalApiClient {
  readonly baseUrl: string;
  readonly session: InMemorySessionStore;
  private readonly fetchImpl: typeof fetch;
  private readonly defaultTimeoutMs: number;
  private readonly maxGetRetries: number;
  private readonly onSessionExpired?: () => void;

  constructor(options: ApiClientOptions) {
    this.baseUrl = validateApiBaseUrl(options.baseUrl);
    this.session = options.session ?? new InMemorySessionStore();
    this.fetchImpl =
      options.fetchImpl ?? ((input, init) => globalThis.fetch(input, init));
    this.defaultTimeoutMs = Math.max(100, Math.min(options.defaultTimeoutMs ?? 10_000, 60_000));
    this.maxGetRetries = Math.max(0, Math.min(options.maxGetRetries ?? 1, MAX_BOUNDED_GET_RETRIES));
    this.onSessionExpired = options.onSessionExpired;
  }

  private async request<T>(
    method: "GET" | "POST" | "PATCH" | "DELETE",
    path: string,
    body?: unknown,
    opts?: RequestOptions
  ): Promise<T> {
    if (!path.startsWith("/") || path.includes("..")) {
      throw new Error(`Invalid API path: ${path}`);
    }
    const headers: Record<string, string> = { ...(opts?.headers ?? {}) };
    if (opts?.idempotencyKey) {
      headers["Idempotency-Key"] = opts.idempotencyKey;
    }
    if (!opts?.skipAuth) {
      const token = this.session.getToken();
      if (token) {
        headers.Authorization = `Bearer ${token}`;
      }
    }

    const isFormData = typeof FormData !== "undefined" && body instanceof FormData;
    const encodedBody =
      body === undefined ? undefined : isFormData ? (body as BodyInit) : JSON.stringify(body);
    if (body !== undefined && !isFormData && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }

    // Only idempotent GET requests may be retried automatically (NET-04/NET-05).
    const maxAttempts = method === "GET" ? 1 + this.maxGetRetries : 1;
    let lastError: unknown;

    for (let attempt = 1; attempt <= maxAttempts; attempt++) {
      const controller = new AbortController();
      const timeoutMs = opts?.timeoutMs ?? this.defaultTimeoutMs;
      let timedOut = false;
      const timer = setTimeout(() => {
        timedOut = true;
        controller.abort();
      }, timeoutMs);

      const onCallerAbort = () => controller.abort();
      if (opts?.signal) {
        if (opts.signal.aborted) {
          clearTimeout(timer);
          throw new GeobalApiError({
            status: 0,
            code: "REQUEST_ABORTED",
            message: "Request was cancelled."
          });
        }
        opts.signal.addEventListener("abort", onCallerAbort, { once: true });
      }

      try {
        const res = await this.fetchImpl(`${this.baseUrl}${path}`, {
          method,
          headers,
          body: encodedBody,
          redirect: opts?.skipAuth ? "follow" : "error",
          signal: controller.signal
        });
        if (res.status === 401 && !opts?.skipAuth) {
          this.session.clear();
          this.onSessionExpired?.();
        }
        if (!res.ok) {
          const apiErr = await parseErrorResponse(res);
          if (method === "GET" && res.status >= 500 && attempt < maxAttempts) {
            lastError = apiErr;
            continue;
          }
          throw apiErr;
        }
        if (res.status === 204) {
          return undefined as T;
        }
        return (await res.json()) as T;
      } catch (err) {
        if (err instanceof GeobalApiError) {
          throw err;
        }
        if (timedOut) {
          lastError = new GeobalApiError({
            status: 0,
            code: "REQUEST_TIMEOUT",
            message: `Request timed out after ${timeoutMs} ms.`
          });
        } else if (err instanceof Error && err.name === "AbortError") {
          throw new GeobalApiError({
            status: 0,
            code: "REQUEST_ABORTED",
            message: "Request was cancelled."
          });
        } else {
          lastError = new GeobalApiError({
            status: 0,
            code: "NETWORK_ERROR",
            message: "Unable to reach the GEOBAL API."
          });
        }
        if (attempt >= maxAttempts) {
          throw lastError;
        }
      } finally {
        clearTimeout(timer);
        if (opts?.signal) {
          opts.signal.removeEventListener("abort", onCallerAbort);
        }
      }
    }

    throw lastError;
  }

  register(payload: { email: string; password: string; full_name: string }) {
    return this.request<Record<string, unknown>>("POST", "/api/v1/auth/register", payload, {
      skipAuth: true
    });
  }

  async login(payload: { email: string; password: string }): Promise<Record<string, unknown>> {
    const res = await this.request<Record<string, unknown>>("POST", "/api/v1/auth/login", payload, {
      skipAuth: true
    });
    if (typeof res.access_token === "string") {
      const expiresIn = typeof res.expires_in === "number" ? res.expires_in : undefined;
      this.session.setSession(res.access_token, expiresIn);
    }
    return res;
  }

  async logout(): Promise<void> {
    try {
      await this.request<void>("POST", "/api/v1/auth/logout");
    } finally {
      this.session.clear();
    }
  }

  getMe(opts?: RequestOptions) {
    return this.request<Record<string, unknown>>("GET", "/api/v1/users/me", undefined, opts);
  }

  updateMe(payload: { full_name?: string; phone_number?: string; preferred_language?: string }) {
    return this.request<Record<string, unknown>>("PATCH", "/api/v1/users/me", payload);
  }

  exportMe(page = 1, pageSize = 50) {
    return this.request<Record<string, unknown>>(
      "GET",
      `/api/v1/users/me/export?page=${page}&page_size=${pageSize}`
    );
  }

  requestAccountDeletion(confirmToken: string) {
    if (confirmToken !== "CONFIRM_DELETE_ACCOUNT") {
      throw new Error("Explicit CONFIRM_DELETE_ACCOUNT token is required.");
    }
    return this.request<Record<string, unknown>>("DELETE", "/api/v1/users/me", undefined, {
      headers: { "X-Confirm-Deletion": confirmToken }
    });
  }

  listFarms(page = 1, pageSize = 25, opts?: RequestOptions) {
    return this.request<Record<string, unknown>>(
      "GET",
      `/api/v1/farms/?page=${page}&page_size=${pageSize}`,
      undefined,
      opts
    );
  }

  createFarm(payload: Record<string, unknown>, idempotencyKey?: string) {
    return this.request<Record<string, unknown>>("POST", "/api/v1/farms/", payload, {
      idempotencyKey
    });
  }

  listFields(farmId?: string, opts?: RequestOptions) {
    const query = farmId ? `?farm_id=${encodeURIComponent(farmId)}` : "";
    return this.request<Record<string, unknown>>("GET", `/api/v1/fields/${query}`, undefined, opts);
  }

  createField(payload: Record<string, unknown>, idempotencyKey?: string) {
    if (payload.boundary !== undefined && payload.boundary !== null) {
      const check = validateGeoJsonGeometry(payload.boundary);
      if (!check.valid) throw new Error(check.reason ?? "Invalid field boundary geometry.");
    }
    return this.request<Record<string, unknown>>("POST", "/api/v1/fields/", payload, {
      idempotencyKey
    });
  }

  listObservations(page = 1, pageSize = 25, opts?: RequestOptions) {
    return this.request<Record<string, unknown>>(
      "GET",
      `/api/v1/crop-health/observations?page=${page}&page_size=${pageSize}`,
      undefined,
      opts
    );
  }

  createObservation(payload: Record<string, unknown>, idempotencyKey?: string) {
    return this.request<Record<string, unknown>>(
      "POST",
      "/api/v1/crop-health/observations",
      payload,
      { idempotencyKey }
    );
  }

  uploadObservationImage(observationId: string, formData: FormData, idempotencyKey?: string) {
    return this.request<Record<string, unknown>>(
      "POST",
      `/api/v1/crop-health/observations/${encodeURIComponent(observationId)}/images`,
      formData,
      { idempotencyKey }
    );
  }

  analyzeObservation(observationId: string, cropCode?: string) {
    const query = cropCode ? `?crop_code=${encodeURIComponent(cropCode)}` : "";
    return this.request<Record<string, unknown>>(
      "POST",
      `/api/v1/crop-health/observations/${encodeURIComponent(observationId)}/analyze${query}`
    );
  }

  getMlStatus(opts?: RequestOptions) {
    return this.request<Record<string, unknown>>("GET", "/api/v1/ml/status", undefined, opts);
  }

  listAlerts(page = 1, pageSize = 25, opts?: RequestOptions) {
    return this.request<Record<string, unknown>>(
      "GET",
      `/api/v1/alerts/?page=${page}&page_size=${pageSize}`,
      undefined,
      opts
    );
  }

  acknowledgeAlert(alertId: string) {
    return this.request<Record<string, unknown>>(
      "PATCH",
      `/api/v1/alerts/${encodeURIComponent(alertId)}/acknowledge`
    );
  }

  getNdviLayer(bbox?: string, opts?: RequestOptions) {
    const query = bbox ? `?bbox=${encodeURIComponent(bbox)}` : "";
    return this.request<Record<string, unknown>>(
      "GET",
      `/api/v1/geo/layers/ndvi${query}`,
      undefined,
      opts
    );
  }

  listDiagnoses(page = 1, pageSize = 25, opts?: RequestOptions) {
    return this.request<Record<string, unknown>>(
      "GET",
      `/api/v1/diagnoses/?page=${page}&page_size=${pageSize}`,
      undefined,
      opts
    );
  }

  listReviewQueue(page = 1, pageSize = 25, opts?: RequestOptions) {
    return this.request<Record<string, unknown>>(
      "GET",
      `/api/v1/diagnoses/review-queue?page=${page}&page_size=${pageSize}`,
      undefined,
      opts
    );
  }

  reviewDiagnosis(diagnosisId: string, payload: Record<string, unknown>) {
    return this.request<Record<string, unknown>>(
      "POST",
      `/api/v1/diagnoses/${encodeURIComponent(diagnosisId)}/expert-reviews`,
      payload
    );
  }
}
