import {
  assertNoSensitivePayloadKeys,
  type ConflictResolutionStrategy,
  type OfflineMutationKind,
  type QueuedMutationRecord,
  type SyncStatus
} from "@geobal/shared-types";
import type { OfflineStore } from "./indexedDbStore";

export interface SyncTransportResult {
  status: number;
  body?: Record<string, unknown> | null;
  errorMessage?: string;
}

export interface OfflineSyncTransport {
  send(mutation: QueuedMutationRecord): Promise<SyncTransportResult>;
}

export interface SyncRunSummary {
  skippedOffline: boolean;
  skippedForeignAccount: number;
  attempted: number;
  synced: number;
  conflicts: number;
  failed: number;
}

export function generateIdempotencyKey(kind: OfflineMutationKind): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `${kind.toLowerCase()}-${crypto.randomUUID()}`;
  }
  const fallback = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
  return `${kind.toLowerCase()}-${fallback}`;
}

export async function enqueueOfflineMutation(
  store: OfflineStore,
  input: {
    kind: OfflineMutationKind;
    endpoint: string;
    method?: "POST" | "PATCH";
    label: string;
    payload: Record<string, unknown>;
    ownerAccountId?: string | null;
    ownerTenantId?: string | null;
    maxAttempts?: number;
  }
): Promise<QueuedMutationRecord> {
  assertNoSensitivePayloadKeys(input.payload);
  const now = new Date().toISOString();
  const id =
    typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
      ? crypto.randomUUID()
      : `mut-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;

  const record: QueuedMutationRecord = {
    id,
    idempotencyKey: generateIdempotencyKey(input.kind),
    kind: input.kind,
    endpoint: input.endpoint,
    method: input.method ?? "POST",
    label: input.label,
    payload: input.payload,
    ownerAccountId: input.ownerAccountId ?? null,
    ownerTenantId: input.ownerTenantId ?? null,
    state: "PENDING",
    attempts: 0,
    maxAttempts: input.maxAttempts ?? 5,
    createdAt: now,
    updatedAt: now,
    lastError: null,
    conflictReason: null,
    serverSnapshot: null,
    resolvedBy: null
  };
  await store.putMutation(record);
  return record;
}

export function createFetchSyncTransport(
  apiBaseUrl: string,
  getAccessToken?: () => string | null,
  timeoutMs = 10_000
): OfflineSyncTransport {
  const base = apiBaseUrl.replace(/\/+$/, "");
  const boundedTimeout = Math.max(100, Math.min(timeoutMs, 60_000));
  return {
    async send(mutation: QueuedMutationRecord): Promise<SyncTransportResult> {
      const headers: Record<string, string> = {
        "Content-Type": "application/json",
        "Idempotency-Key": mutation.idempotencyKey
      };
      const token = getAccessToken?.() ?? null;
      if (token) {
        headers.Authorization = `Bearer ${token}`;
      }
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), boundedTimeout);
      try {
        const res = await fetch(`${base}${mutation.endpoint}`, {
          method: mutation.method,
          headers,
          redirect: token ? "error" : "follow",
          body: JSON.stringify(mutation.payload),
          signal: controller.signal
        });
        let parsed: Record<string, unknown> | null = null;
        try {
          const json: unknown = await res.json();
          if (json && typeof json === "object" && !Array.isArray(json)) {
            parsed = json as Record<string, unknown>;
          }
        } catch {
          parsed = null;
        }
        const retryAfter = res.status === 429 ? res.headers.get("retry-after") : null;
        return {
          status: res.status,
          body: parsed,
          errorMessage: res.ok
            ? undefined
            : retryAfter
              ? `HTTP 429 (Retry-After: ${retryAfter}s)`
              : `HTTP ${res.status}`
        };
      } catch (err) {
        if (err instanceof Error && err.name === "AbortError") {
          return {
            status: 0,
            body: null,
            errorMessage: `Request timed out after ${boundedTimeout} ms`
          };
        }
        return {
          status: 0,
          body: null,
          errorMessage: err instanceof Error ? err.message : "Network error"
        };
      } finally {
        clearTimeout(timer);
      }
    }
  };
}

export async function syncPendingMutations(
  store: OfflineStore,
  transport: OfflineSyncTransport,
  options: {
    isOnline: boolean;
    requireAuth?: boolean;
    hasAuthSession?: boolean;
    activeAccountId?: string | null;
    activeTenantId?: string | null;
    onSessionExpired?: () => void;
  }
): Promise<SyncRunSummary> {
  if (!options.isOnline) {
    return {
      skippedOffline: true,
      skippedForeignAccount: 0,
      attempted: 0,
      synced: 0,
      conflicts: 0,
      failed: 0
    };
  }
  if (options.requireAuth && !options.hasAuthSession) {
    options.onSessionExpired?.();
    return {
      skippedOffline: false,
      skippedForeignAccount: 0,
      attempted: 0,
      synced: 0,
      conflicts: 0,
      failed: 0
    };
  }

  const all = await store.listMutations();
  const eligible = all.filter(
    (m) =>
      m.state === "PENDING" ||
      (m.state === "FAILED" && m.attempts < m.maxAttempts)
  );

  let attempted = 0;
  let skippedForeignAccount = 0;
  let synced = 0;
  let conflicts = 0;
  let failed = 0;

  for (const item of eligible) {
    const accountMismatch =
      Boolean(item.ownerAccountId) &&
      Boolean(options.activeAccountId || options.requireAuth) &&
      item.ownerAccountId !== (options.activeAccountId ?? null);
    const tenantMismatch =
      Boolean(item.ownerTenantId) &&
      Boolean(options.activeTenantId) &&
      item.ownerTenantId !== options.activeTenantId;
    if (accountMismatch || tenantMismatch) {
      skippedForeignAccount += 1;
      continue;
    }

    attempted += 1;
    const now = new Date().toISOString();
    const syncing: QueuedMutationRecord = {
      ...item,
      state: "SYNCING",
      attempts: item.attempts + 1,
      updatedAt: now
    };
    await store.putMutation(syncing);

    const result = await transport.send(syncing);
    const doneAt = new Date().toISOString();

    if (result.status >= 200 && result.status < 300) {
      await store.putMutation({
        ...syncing,
        state: "SYNCED",
        updatedAt: doneAt,
        lastError: null,
        conflictReason: null
      });
      synced += 1;
      continue;
    }

    if (result.status === 401 || result.status === 403) {
      await store.putMutation({
        ...syncing,
        state: "FAILED",
        attempts: syncing.maxAttempts,
        updatedAt: doneAt,
        lastError:
          result.status === 401
            ? "SESSION_EXPIRED: Sign in again before retrying queued changes."
            : "FORBIDDEN: You are not authorized to replay this mutation."
      });
      failed += 1;
      options.onSessionExpired?.();
      break;
    }

    if (result.status === 409) {
      const reason =
        typeof result.body?.message === "string"
          ? result.body.message
          : result.errorMessage ?? "Server version diverged from local draft (409 Conflict).";
      await store.putMutation({
        ...syncing,
        state: "CONFLICT",
        updatedAt: doneAt,
        lastError: reason,
        conflictReason: reason,
        serverSnapshot: result.body ?? null
      });
      conflicts += 1;
      continue;
    }

    // Ambiguous network/timeout errors (status 0) preserve the original idempotencyKey
    // and stop without auto-looping retries in the same sync run.
    const isNonRetryableClientError =
      result.status >= 400 &&
      result.status < 500 &&
      result.status !== 408 &&
      result.status !== 429;
    await store.putMutation({
      ...syncing,
      state: "FAILED",
      attempts: isNonRetryableClientError ? syncing.maxAttempts : syncing.attempts,
      updatedAt: doneAt,
      lastError: result.errorMessage ?? `Sync failed (HTTP ${result.status}).`
    });
    failed += 1;
  }

  return {
    skippedOffline: false,
    skippedForeignAccount,
    attempted,
    synced,
    conflicts,
    failed
  };
}

export async function resolveMutationConflict(
  store: OfflineStore,
  mutationId: string,
  strategy: ConflictResolutionStrategy
): Promise<QueuedMutationRecord | null> {
  const existing = await store.getMutation(mutationId);
  if (!existing) return null;
  const now = new Date().toISOString();

  if (strategy === "KEEP_SERVER") {
    const updated: QueuedMutationRecord = {
      ...existing,
      state: "SYNCED",
      resolvedBy: "KEEP_SERVER",
      conflictReason: null,
      lastError: null,
      updatedAt: now
    };
    await store.putMutation(updated);
    return updated;
  }

  if (strategy === "KEEP_CLIENT_RETRY") {
    const updated: QueuedMutationRecord = {
      ...existing,
      idempotencyKey: generateIdempotencyKey(existing.kind),
      state: "PENDING",
      attempts: 0,
      resolvedBy: "KEEP_CLIENT_RETRY",
      conflictReason: null,
      lastError: null,
      updatedAt: now
    };
    await store.putMutation(updated);
    return updated;
  }

  const discarded: QueuedMutationRecord = {
    ...existing,
    state: "DISCARDED",
    resolvedBy: "DISCARD_LOCAL",
    updatedAt: now
  };
  await store.putMutation(discarded);
  return discarded;
}

export function deriveOverallSyncStatus(input: {
  isOnline: boolean;
  mutations: QueuedMutationRecord[];
}): SyncStatus {
  if (!input.isOnline) {
    return "OFFLINE_CACHED";
  }
  const hasConflictOrFailure = input.mutations.some(
    (m) => m.state === "CONFLICT" || m.state === "FAILED"
  );
  if (hasConflictOrFailure) {
    return "SYNC_FAILED";
  }
  const hasPending = input.mutations.some(
    (m) => m.state === "PENDING" || m.state === "SYNCING"
  );
  if (hasPending) {
    return "PENDING_UPLOAD";
  }
  return "SYNCED";
}

export interface SwRegistrationResult {
  supported: boolean;
  registered: boolean;
  backgroundSyncSupported: boolean;
  message: string;
}

interface SyncCapableRegistration extends ServiceWorkerRegistration {
  sync?: {
    register(tag: string): Promise<void>;
  };
}

export async function registerServiceWorkerAndBackgroundSync(): Promise<SwRegistrationResult> {
  if (typeof window === "undefined" || !("serviceWorker" in navigator)) {
    return {
      supported: false,
      registered: false,
      backgroundSyncSupported: false,
      message: "Service Worker not supported in this browser; manual sync remains available."
    };
  }
  try {
    const reg = (await navigator.serviceWorker.register("/sw.js", {
      scope: "/"
    })) as SyncCapableRegistration;
    const bgSync = Boolean(reg.sync && typeof reg.sync.register === "function");
    if (bgSync && reg.sync) {
      try {
        await reg.sync.register("geobal-offline-sync");
      } catch {
        // Permission or browser policy may decline background sync; manual retry stays active.
      }
    }
    return {
      supported: true,
      registered: true,
      backgroundSyncSupported: bgSync,
      message: bgSync
        ? "Service Worker & Background Sync active."
        : "Service Worker active (manual retry fallback ready)."
    };
  } catch (err) {
    return {
      supported: true,
      registered: false,
      backgroundSyncSupported: false,
      message: err instanceof Error ? err.message : "Service Worker registration failed."
    };
  }
}
