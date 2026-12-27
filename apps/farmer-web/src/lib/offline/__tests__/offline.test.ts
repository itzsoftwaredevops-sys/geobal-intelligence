import { describe, expect, it, vi } from "vitest";
import { InMemoryOfflineStore } from "@/lib/offline/indexedDbStore";
import {
  computeConstrainedDimensions,
  validateImageFileForCapture
} from "@/lib/offline/imageCompression";
import { evaluateOnDeviceOnnxGate, MAX_MOBILE_ONNX_BYTES } from "@/lib/offline/onnxDeviceGate";
import {
  deriveOverallSyncStatus,
  enqueueOfflineMutation,
  resolveMutationConflict,
  syncPendingMutations,
  type OfflineSyncTransport
} from "@/lib/offline/syncEngine";
import { buildBundledOfflinePack } from "@/lib/offline/defaultOfflinePack";

describe("Phase 13 offline sync engine, compression & ONNX gate", () => {
  it("queues mutations with Idempotency-Key and skips sync cleanly while offline", async () => {
    const store = new InMemoryOfflineStore();
    const mut = await enqueueOfflineMutation(store, {
      kind: "FIELD_DRAFT_CREATE",
      endpoint: "/api/v1/fields/",
      label: "North Plot",
      payload: { name: "North Plot" }
    });
    expect(mut.state).toBe("PENDING");
    expect(mut.idempotencyKey).toMatch(/^field_draft_create-/);

    const transport: OfflineSyncTransport = {
      async send() {
        throw new Error("Should not be called while offline");
      }
    };

    const offlineSummary = await syncPendingMutations(store, transport, { isOnline: false });
    expect(offlineSummary.skippedOffline).toBe(true);
    expect(offlineSummary.attempted).toBe(0);
    expect((await store.getMutation(mut.id))?.attempts).toBe(0);
    expect(
      deriveOverallSyncStatus({ isOnline: false, mutations: await store.listMutations() })
    ).toBe("OFFLINE_CACHED");
  });

  it("handles 201 synced, 409 conflict + all 3 resolutions, 503 retries & 400 non-retryable", async () => {
    const store = new InMemoryOfflineStore();
    const mOk = await enqueueOfflineMutation(store, {
      kind: "FIELD_DRAFT_CREATE",
      endpoint: "/api/v1/fields/",
      label: "OK Field",
      payload: { n: 1 }
    });
    const mConflict = await enqueueOfflineMutation(store, {
      kind: "FIELD_DRAFT_CREATE",
      endpoint: "/api/v1/fields/",
      label: "Conflict Field",
      payload: { n: 2 }
    });
    const mTemp = await enqueueOfflineMutation(store, {
      kind: "OBSERVATION_CREATE",
      endpoint: "/api/v1/crop-health/observations",
      label: "Transient 503",
      payload: { n: 3 }
    });
    const mBad = await enqueueOfflineMutation(store, {
      kind: "OBSERVATION_CREATE",
      endpoint: "/api/v1/crop-health/observations",
      label: "Bad 400",
      payload: { n: 4 }
    });

    const transport: OfflineSyncTransport = {
      async send(m) {
        if (m.id === mOk.id) return { status: 201, body: { id: "srv-1" } };
        if (m.id === mConflict.id) {
          return { status: 409, body: { message: "Diverged on server" } };
        }
        if (m.id === mTemp.id) return { status: 503, errorMessage: "HTTP 503" };
        return { status: 400, errorMessage: "HTTP 400" };
      }
    };

    const summary = await syncPendingMutations(store, transport, { isOnline: true });
    expect(summary).toEqual({
      skippedOffline: false,
      skippedForeignAccount: 0,
      attempted: 4,
      synced: 1,
      conflicts: 1,
      failed: 2
    });
    expect((await store.getMutation(mOk.id))?.state).toBe("SYNCED");
    expect((await store.getMutation(mConflict.id))?.state).toBe("CONFLICT");
    expect((await store.getMutation(mTemp.id))?.attempts).toBe(1);
    expect((await store.getMutation(mBad.id))?.attempts).toBe(mBad.maxAttempts);
    expect(
      deriveOverallSyncStatus({ isOnline: true, mutations: await store.listMutations() })
    ).toBe("SYNC_FAILED");

    const origKey = (await store.getMutation(mConflict.id))?.idempotencyKey;
    const retried = await resolveMutationConflict(store, mConflict.id, "KEEP_CLIENT_RETRY");
    expect(retried?.state).toBe("PENDING");
    expect(retried?.idempotencyKey).not.toBe(origKey);

    const keptServer = await resolveMutationConflict(store, mConflict.id, "KEEP_SERVER");
    expect(keptServer?.state).toBe("SYNCED");
    expect(keptServer?.resolvedBy).toBe("KEEP_SERVER");

    const discarded = await resolveMutationConflict(store, mConflict.id, "DISCARD_LOCAL");
    expect(discarded?.state).toBe("DISCARDED");
  });

  it("validates capture MIME/size and constrains dimensions without upscaling", () => {
    expect(validateImageFileForCapture({ type: "image/jpeg", size: 2048 }).valid).toBe(true);
    expect(validateImageFileForCapture({ type: "image/svg+xml", size: 512 }).valid).toBe(false);
    expect(validateImageFileForCapture({ type: "image/png", size: 12 * 1024 * 1024 }).valid).toBe(
      false
    );
    expect(computeConstrainedDimensions(4000, 2000, 1280)).toEqual({ width: 1280, height: 640 });
    expect(computeConstrainedDimensions(800, 600, 1280)).toEqual({ width: 800, height: 600 });
  });

  it("enforces honest on-device ONNX gate states and ships 5-locale bundled KB", () => {
    const noModel = evaluateOnDeviceOnnxGate({
      webAssemblyAvailable: true,
      validatedManifest: null
    });
    expect(noModel.status).toBe("NOT_TRAINED");
    expect(noModel.enabled).toBe(false);

    const noWasm = evaluateOnDeviceOnnxGate({
      webAssemblyAvailable: false,
      validatedManifest: {
        modelVersion: "cv-mini-1",
        artifactBytes: 1024,
        sha256: "a".repeat(64),
        independentEvalPassed: true
      }
    });
    expect(noWasm.status).toBe("MODEL_UNAVAILABLE");

    const oversize = evaluateOnDeviceOnnxGate({
      webAssemblyAvailable: true,
      validatedManifest: {
        modelVersion: "cv-mini-1",
        artifactBytes: MAX_MOBILE_ONNX_BYTES + 1,
        sha256: "a".repeat(64),
        independentEvalPassed: true
      }
    });
    expect(oversize.status).toBe("MODEL_UNAVAILABLE");

    const pack = buildBundledOfflinePack("ha");
    expect(pack.articles.length).toBeGreaterThanOrEqual(5);
    const first = pack.articles[0];
    expect(first).toBeDefined();
    expect(first?.title.ha.length ?? 0).toBeGreaterThan(5);
    expect(first?.voiceScript.fr.length ?? 0).toBeGreaterThan(5);
  });

  it("halts mutation replay without auth session or on HTTP 401 expiry (NET-07/NET-08)", async () => {
    vi.useFakeTimers();
    try {
      vi.setSystemTime(new Date("2026-12-27T10:00:00.000Z"));
      const store = new InMemoryOfflineStore();
      const m1 = await enqueueOfflineMutation(store, {
        kind: "OBSERVATION_CREATE",
        endpoint: "/api/v1/crop-health/observations",
        label: "Obs 1",
        payload: { n: 1 }
      });
      const m2 = await enqueueOfflineMutation(store, {
        kind: "OBSERVATION_CREATE",
        endpoint: "/api/v1/crop-health/observations",
        label: "Obs 2",
        payload: { n: 2 }
      });

      let expiredCount = 0;
      const noAuth = await syncPendingMutations(
        store,
        {
          async send() {
            throw new Error("Must not replay without auth session");
          }
        },
        {
          isOnline: true,
          requireAuth: true,
          hasAuthSession: false,
          onSessionExpired: () => {
            expiredCount += 1;
          }
        }
      );
      expect(noAuth.attempted).toBe(0);
      expect(expiredCount).toBe(1);

      const attemptedIds: string[] = [];
      const on401 = await syncPendingMutations(
        store,
        {
          async send(m) {
            attemptedIds.push(m.id);
            return { status: 401, errorMessage: "HTTP 401" };
          }
        },
        {
          isOnline: true,
          requireAuth: true,
          hasAuthSession: true,
          onSessionExpired: () => {
            expiredCount += 1;
          }
        }
      );
      expect(attemptedIds).toEqual([m1.id]); // Equivalent timestamps preserve insertion order; halts before m2
      expect(on401.failed).toBe(1);
      expect(expiredCount).toBe(2);
      expect((await store.getMutation(m1.id))?.lastError).toContain("SESSION_EXPIRED");
      expect((await store.getMutation(m2.id))?.attempts).toBe(0);
      expect((await store.getMutation(m2.id))?.lastError).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it("handles distinct timestamps, retriable 503 replay, stable id/idempotencyKey, and duplicate protection (P30-OFF-01)", async () => {
    vi.useFakeTimers();
    try {
      const store = new InMemoryOfflineStore();
      vi.setSystemTime(new Date("2026-12-27T10:00:00.000Z"));
      const older = await enqueueOfflineMutation(store, {
        kind: "OBSERVATION_CREATE",
        endpoint: "/api/v1/crop-health/observations",
        label: "Older Obs",
        payload: { seq: 1 }
      });
      vi.setSystemTime(new Date("2026-12-27T10:00:00.010Z"));
      const newer = await enqueueOfflineMutation(store, {
        kind: "OBSERVATION_CREATE",
        endpoint: "/api/v1/crop-health/observations",
        label: "Newer Obs",
        payload: { seq: 2 }
      });

      const ordered = await store.listMutations();
      expect(ordered.map((m) => m.id)).toEqual([newer.id, older.id]);

      const firstAttempted: string[] = [];
      const first401 = await syncPendingMutations(
        store,
        {
          async send(m) {
            firstAttempted.push(m.id);
            return { status: 401, errorMessage: "HTTP 401" };
          }
        },
        {
          isOnline: true,
          requireAuth: true,
          hasAuthSession: true
        }
      );
      expect(first401.failed).toBe(1);
      expect(firstAttempted).toEqual([newer.id]);
      expect((await store.getMutation(newer.id))?.lastError).toContain("SESSION_EXPIRED");
      const olderAfter401 = await store.getMutation(older.id);
      expect(olderAfter401?.state).toBe("PENDING");
      expect(olderAfter401?.attempts).toBe(0);
      expect(olderAfter401?.lastError).toBeNull();

      const retryStore = new InMemoryOfflineStore();
      vi.setSystemTime(new Date("2026-12-27T10:00:01.000Z"));
      const queued = await enqueueOfflineMutation(retryStore, {
        kind: "FIELD_DRAFT_CREATE",
        endpoint: "/api/v1/fields/",
        label: "Retry Field",
        payload: { name: "Plot R" }
      });

      const seenKeys: string[] = [];
      const pass503 = await syncPendingMutations(
        retryStore,
        {
          async send(m) {
            seenKeys.push(m.idempotencyKey);
            return { status: 503, errorMessage: "HTTP 503" };
          }
        },
        { isOnline: true }
      );
      expect(pass503.failed).toBe(1);
      const after503 = await retryStore.getMutation(queued.id);
      expect(after503?.state).toBe("FAILED");
      expect(after503?.attempts).toBe(1);
      expect(after503?.attempts).toBeLessThan(after503?.maxAttempts ?? 0);
      expect(after503?.lastError).toBe("HTTP 503");
      expect(after503?.id).toBe(queued.id);
      expect(after503?.idempotencyKey).toBe(queued.idempotencyKey);

      const pass201 = await syncPendingMutations(
        retryStore,
        {
          async send(m) {
            seenKeys.push(m.idempotencyKey);
            return { status: 201, body: { id: "srv-r" } };
          }
        },
        { isOnline: true }
      );
      expect(pass201.synced).toBe(1);
      expect(seenKeys).toEqual([queued.idempotencyKey, queued.idempotencyKey]);
      const after201 = await retryStore.getMutation(queued.id);
      expect(after201?.state).toBe("SYNCED");
      expect(after201?.lastError).toBeNull();

      let thirdCalls = 0;
      const passDup = await syncPendingMutations(
        retryStore,
        {
          async send() {
            thirdCalls += 1;
            return { status: 201, body: { id: "srv-r" } };
          }
        },
        { isOnline: true }
      );
      expect(passDup.attempted).toBe(0);
      expect(thirdCalls).toBe(0);
    } finally {
      vi.useRealTimers();
    }
  });

  it("prevents Account B from replaying Account A queued writes and rejects credential payloads (P28-SEC-05)", async () => {
    const store = new InMemoryOfflineStore();

    await expect(
      enqueueOfflineMutation(store, {
        kind: "FIELD_DRAFT_CREATE",
        endpoint: "/api/v1/fields/",
        label: "Leaked secret",
        payload: { name: "Plot", access_token: "must-reject" }
      })
    ).rejects.toThrow(/access_token/);

    const mutA = await enqueueOfflineMutation(store, {
      kind: "FIELD_DRAFT_CREATE",
      endpoint: "/api/v1/fields/",
      label: "Account A Plot",
      ownerAccountId: "user-a",
      ownerTenantId: "org-a",
      payload: { name: "Plot A" }
    });
    const mutB = await enqueueOfflineMutation(store, {
      kind: "FIELD_DRAFT_CREATE",
      endpoint: "/api/v1/fields/",
      label: "Account B Plot",
      ownerAccountId: "user-b",
      ownerTenantId: "org-b",
      payload: { name: "Plot B" }
    });

    const sentIds: string[] = [];
    const summaryB = await syncPendingMutations(
      store,
      {
        async send(m) {
          sentIds.push(m.id);
          return { status: 201, body: { id: "srv-b" } };
        }
      },
      {
        isOnline: true,
        requireAuth: true,
        hasAuthSession: true,
        activeAccountId: "user-b",
        activeTenantId: "org-b"
      }
    );

    expect(sentIds).toEqual([mutB.id]);
    expect(summaryB.skippedForeignAccount).toBe(1);
    expect(summaryB.synced).toBe(1);
    // Account A's draft is preserved untouched, never discarded or replayed by Account B.
    expect((await store.getMutation(mutA.id))?.state).toBe("PENDING");
    expect((await store.getMutation(mutA.id))?.attempts).toBe(0);
    expect((await store.getMutation(mutB.id))?.state).toBe("SYNCED");
  });
});
