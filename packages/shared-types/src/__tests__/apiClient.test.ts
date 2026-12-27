import { describe, expect, it, vi } from "vitest";
import {
  GeobalApiClient,
  GeobalApiError,
  InMemorySessionStore,
  assertNoSensitivePayloadKeys,
  classifyCropHealthState,
  resolveRuntimeApiBaseUrl,
  validateApiBaseUrl,
  validateCoordinates,
  validateGeoJsonGeometry
} from "../apiClient";

function jsonRes(body: unknown, status = 200, headers?: Record<string, string>): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...(headers ?? {}) }
  });
}

describe("Phase 27 GeobalApiClient & contract safeguards", () => {
  it("keeps bearer tokens strictly in memory and clears on logout or 401 expiry", async () => {
    window.localStorage.clear();
    window.sessionStorage.clear();
    const expired = vi.fn();
    const session = new InMemorySessionStore();

    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(jsonRes({ access_token: "tok-syn-123", expires_in: 3600 }))
      .mockResolvedValueOnce(jsonRes({ id: "u1" }, 200))
      .mockResolvedValueOnce(jsonRes({ detail: "Token expired" }, 401))
      .mockResolvedValueOnce(new Response(null, { status: 204 }));

    const client = new GeobalApiClient({
      baseUrl: "http://127.0.0.1:8000",
      session,
      fetchImpl: fetchMock,
      onSessionExpired: expired
    });

    await client.login({ email: "f@example.invalid", password: "SafePassword123" });
    expect(session.isAuthenticated()).toBe(true);
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);

    await client.getMe();
    await expect(client.listFarms()).rejects.toMatchObject({ status: 401 });
    expect(session.isAuthenticated()).toBe(false);
    expect(expired).toHaveBeenCalledTimes(1);

    await client.logout();
    expect(session.getToken()).toBeNull();
  });

  it("blocks direct browser calls to private CropVision service URLs (INT-07)", () => {
    expect(() => validateApiBaseUrl("http://127.0.0.1:8001")).toThrow(/CropVision/);
    expect(() => validateApiBaseUrl("https://api.example.invalid/v1/infer")).toThrow(/CropVision/);
    expect(() => validateApiBaseUrl("ftp://api.example.invalid")).toThrow(/http/);
    expect(validateApiBaseUrl("https://api.example.invalid///")).toBe("https://api.example.invalid");
  });

  it("retries bounded idempotent GETs on 5xx but never auto-retries POST mutations", async () => {
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(jsonRes({ error: { code: "UPSTREAM", message: "temp" } }, 503))
      .mockResolvedValueOnce(jsonRes({ default_status: "NOT_TRAINED" }, 200))
      .mockResolvedValueOnce(jsonRes({ error: { code: "UPSTREAM", message: "fail" } }, 503));

    const client = new GeobalApiClient({
      baseUrl: "http://127.0.0.1:8000",
      fetchImpl: fetchMock,
      maxGetRetries: 1
    });

    const ml = await client.getMlStatus();
    expect(ml.default_status).toBe("NOT_TRAINED");
    expect(fetchMock).toHaveBeenCalledTimes(2);

    await expect(
      client.createObservation({ field_id: "f1" }, "idem-1")
    ).rejects.toBeInstanceOf(GeobalApiError);
    expect(fetchMock).toHaveBeenCalledTimes(3); // POST called exactly once
  });

  it("parses 429 Retry-After and classifies CropVision states truthfully", async () => {
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValueOnce(
      jsonRes(
        { error: { code: "INFERENCE_RATE_LIMITED", message: "Too many requests", request_id: "r1" } },
        429,
        { "Retry-After": "12" }
      )
    );
    const client = new GeobalApiClient({
      baseUrl: "http://127.0.0.1:8000",
      fetchImpl: fetchMock
    });

    try {
      await client.analyzeObservation("obs-1", "maize");
      throw new Error("Expected 429 error");
    } catch (err) {
      expect(err).toBeInstanceOf(GeobalApiError);
      const apiErr = err as GeobalApiError;
      expect(apiErr.status).toBe(429);
      expect(apiErr.retryAfterSeconds).toBe(12);
      expect(apiErr.requestId).toBe("r1");
    }

    expect(classifyCropHealthState({ cropVisionStatus: "NOT_TRAINED" })).toBe(
      "ANALYSIS_UNAVAILABLE_NOT_TRAINED"
    );
    expect(classifyCropHealthState({ httpStatus: 429 })).toBe("RATE_LIMITED");
    expect(classifyCropHealthState({ httpStatus: 503 })).toBe("SERVICE_UNAVAILABLE");
    expect(classifyCropHealthState({ cropVisionStatus: "UNCERTAIN_HUMAN_REVIEW_REQUIRED" })).toBe(
      "UNCERTAIN_HUMAN_REVIEW_REQUIRED"
    );
    expect(classifyCropHealthState({ cropVisionStatus: "PREDICTED" })).toBe("SCREENING_RESULT_ONLY");
  });

  it("enforces bounded timeout, cancellation, and explicit account deletion token", async () => {
    const neverFetch = vi.fn<typeof fetch>((_url, init) => {
      return new Promise((_resolve, reject) => {
        init?.signal?.addEventListener("abort", () => {
          const e = new Error("Aborted");
          e.name = "AbortError";
          reject(e);
        });
      });
    });
    const client = new GeobalApiClient({
      baseUrl: "http://127.0.0.1:8000",
      fetchImpl: neverFetch,
      defaultTimeoutMs: 100
    });

    await expect(client.listFarms()).rejects.toMatchObject({ code: "REQUEST_TIMEOUT" });

    const ac = new AbortController();
    ac.abort();
    await expect(client.listFarms(1, 25, { signal: ac.signal })).rejects.toMatchObject({
      code: "REQUEST_ABORTED"
    });

    expect(() => client.requestAccountDeletion("WRONG")).toThrow(/CONFIRM_DELETE_ACCOUNT/);
  });

  it("validates GeoJSON Point/Polygon coordinates and bounded vertex count", () => {
    expect(validateCoordinates(8.5167, 12.0).valid).toBe(true);
    expect(validateCoordinates(181, 12).valid).toBe(false);
    expect(validateCoordinates(8, -91).valid).toBe(false);
    expect(validateCoordinates(Number.NaN, 12).valid).toBe(false);

    expect(
      validateGeoJsonGeometry({
        type: "Polygon",
        coordinates: [
          [
            [8.5, 12.0],
            [8.6, 12.0],
            [8.6, 12.1],
            [8.5, 12.0]
          ]
        ]
      }).valid
    ).toBe(true);

    // Unclosed polygon rejected
    expect(
      validateGeoJsonGeometry({
        type: "Polygon",
        coordinates: [
          [
            [8.5, 12.0],
            [8.6, 12.0],
            [8.6, 12.1],
            [8.55, 12.05]
          ]
        ]
      }).valid
    ).toBe(false);

    // Unsupported type rejected
    expect(validateGeoJsonGeometry({ type: "LineString", coordinates: [] }).valid).toBe(false);
  });

  it("uses expert-reviews and review-queue routes with redirect:error on auth calls (P28-28A)", async () => {
    const captured: Array<{ url: string; init?: RequestInit }> = [];
    const fetchMock = vi.fn<typeof fetch>(async (url, init) => {
      captured.push({ url: String(url), init });
      return jsonRes({ data: [] }, 200);
    });
    const session = new InMemorySessionStore();
    session.setSession("tok-ops-123", 300);
    const client = new GeobalApiClient({
      baseUrl: "http://127.0.0.1:8000",
      session,
      fetchImpl: fetchMock
    });

    await client.listReviewQueue(2, 10);
    await client.reviewDiagnosis("diag-42", { decision: "CONFIRM", notes: "ok" });

    expect(captured[0]?.url).toBe("http://127.0.0.1:8000/api/v1/diagnoses/review-queue?page=2&page_size=10");
    expect(captured[0]?.init?.redirect).toBe("error");
    expect(captured[1]?.url).toBe("http://127.0.0.1:8000/api/v1/diagnoses/diag-42/expert-reviews");
    expect(captured[1]?.init?.redirect).toBe("error");
  });

  it("rejects sensitive credential keys and restricts runtime API base override to loopback", () => {
    expect(() => assertNoSensitivePayloadKeys({ name: "Plot A" })).not.toThrow();
    expect(() => assertNoSensitivePayloadKeys({ nested: { access_token: "abc" } })).toThrow(
      /access_token/
    );
    expect(() => assertNoSensitivePayloadKeys({ password: "secret" })).toThrow(/password/);

    expect(resolveRuntimeApiBaseUrl("https://api.example.invalid/")).toBe(
      "https://api.example.invalid"
    );
    window.history.replaceState({}, "", "/?apiBase=http://127.0.0.1:9000");
    expect(resolveRuntimeApiBaseUrl("")).toBe("http://127.0.0.1:9000");
    window.history.replaceState({}, "", "/?apiBase=https://evil.example.invalid");
    expect(() => resolveRuntimeApiBaseUrl("")).toThrow(/loopback/);
    window.history.replaceState({}, "", "/?apiBase=http://127.0.0.1:8001");
    expect(() => resolveRuntimeApiBaseUrl("")).toThrow(/CropVision/);
    window.history.replaceState({}, "", "/");
  });

  it("invokes globalThis.fetch without binding this to GeobalApiClient (avoids browser Illegal invocation)", async () => {
    const originalFetch = globalThis.fetch;
    let calls = 0;
    const receiverSensitiveFetch: typeof fetch = function (this: unknown) {
      if (this !== globalThis) {
        throw new TypeError("Failed to execute 'fetch' on 'Window': Illegal invocation");
      }
      calls += 1;
      return Promise.resolve(jsonRes({ default_status: "NOT_TRAINED" }, 200));
    };

    // Negative control: calling a captured receiver-sensitive fetch via an object holder fails.
    const legacyHolder = { fetchImpl: receiverSensitiveFetch };
    expect(() =>
      legacyHolder.fetchImpl("http://127.0.0.1:8000/api/v1/ml/status")
    ).toThrow(/Illegal invocation/);

    globalThis.fetch = receiverSensitiveFetch;
    try {
      const client = new GeobalApiClient({ baseUrl: "http://127.0.0.1:8000" });
      const res = await client.getMlStatus();
      expect(res.default_status).toBe("NOT_TRAINED");
      expect(calls).toBe(1);
    } finally {
      globalThis.fetch = originalFetch;
    }
  });
});
