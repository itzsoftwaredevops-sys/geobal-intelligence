"use client";

import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "@geobal/localization";
import {
  GeobalApiClient,
  GeobalApiError,
  InMemorySessionStore,
  resolveRuntimeApiBaseUrl,
  type ConflictResolutionStrategy,
  type CropCode,
  type FieldRecord,
  type LocalImageDraftRecord,
  type OfflineKnowledgePackCache,
  type OnDeviceOnnxGateStatus,
  type QueuedMutationRecord,
  type SupportedLocale,
  type SyncStatus
} from "@geobal/shared-types";
import { buildBundledOfflinePack } from "@/lib/offline/defaultOfflinePack";
import { createOfflineStore, type OfflineStore } from "@/lib/offline/indexedDbStore";
import { evaluateOnDeviceOnnxGate, isWebAssemblyAvailable } from "@/lib/offline/onnxDeviceGate";
import {
  createFetchSyncTransport,
  deriveOverallSyncStatus,
  enqueueOfflineMutation,
  registerServiceWorkerAndBackgroundSync,
  resolveMutationConflict,
  syncPendingMutations,
  type SwRegistrationResult,
  type SyncRunSummary
} from "@/lib/offline/syncEngine";

interface OfflineContextValue {
  storageBackend: "indexeddb" | "memory";
  browserOnline: boolean;
  simulatedOffline: boolean;
  isEffectivelyOnline: boolean;
  overallSyncStatus: SyncStatus;
  mutations: QueuedMutationRecord[];
  localFields: FieldRecord[];
  imageDrafts: LocalImageDraftRecord[];
  knowledgePack: OfflineKnowledgePackCache;
  swStatus: SwRegistrationResult;
  onnxGate: OnDeviceOnnxGateStatus;
  lastSyncSummary: SyncRunSummary | null;
  lastWeatherSyncedAt: string | null;
  apiConfigured: boolean;
  apiBaseUrl: string | null;
  apiClient: GeobalApiClient | null;
  isAuthenticated: boolean;
  sessionAccountId: string | null;
  sessionTenantId: string | null;
  sessionEmail: string | null;
  sessionLoading: boolean;
  sessionError: string | null;
  signIn: (email: string, password: string) => Promise<boolean>;
  signOut: () => Promise<void>;
  toggleSimulatedOffline: () => void;
  queueFieldDraft: (input: { name: string; crop: CropCode; areaHa?: number }) => Promise<void>;
  queueObservationCapture: (draft: LocalImageDraftRecord) => Promise<void>;
  queueAdvisorQuestion: (question: string, cropCode: CropCode) => Promise<void>;
  runSyncNow: () => Promise<SyncRunSummary>;
  resolveConflict: (mutationId: string, strategy: ConflictResolutionStrategy) => Promise<void>;
  injectDemoConflict: () => Promise<void>;
  refreshKnowledgePack: (locale: SupportedLocale) => Promise<void>;
}

const OfflineContext = createContext<OfflineContextValue | null>(null);

const DEFAULT_SW_STATUS: SwRegistrationResult = {
  supported: false,
  registered: false,
  backgroundSyncSupported: false,
  message: "Service Worker registration pending..."
};

const DEFAULT_ONNX_GATE: OnDeviceOnnxGateStatus = evaluateOnDeviceOnnxGate({
  webAssemblyAvailable: false,
  validatedManifest: null
});

function notifySwClearPrivateState(): void {
  if (typeof navigator !== "undefined" && "serviceWorker" in navigator) {
    navigator.serviceWorker.controller?.postMessage({ type: "GEOBAL_LOGOUT" });
  }
}

export function OfflineProvider({ children }: { children: React.ReactNode }) {
  const { locale } = useTranslation();
  const storeRef = useRef<OfflineStore | null>(null);
  const sessionStoreRef = useRef<InMemorySessionStore>(new InMemorySessionStore());

  const [storageBackend, setStorageBackend] = useState<"indexeddb" | "memory">("memory");
  const [browserOnline, setBrowserOnline] = useState(true);
  const [simulatedOffline, setSimulatedOffline] = useState(false);
  const [mutations, setMutations] = useState<QueuedMutationRecord[]>([]);
  const [localFields, setLocalFields] = useState<FieldRecord[]>([]);
  const [imageDrafts, setImageDrafts] = useState<LocalImageDraftRecord[]>([]);
  const [knowledgePack, setKnowledgePack] = useState<OfflineKnowledgePackCache>(() =>
    buildBundledOfflinePack(locale)
  );
  const [swStatus, setSwStatus] = useState<SwRegistrationResult>(DEFAULT_SW_STATUS);
  const [onnxGate, setOnnxGate] = useState<OnDeviceOnnxGateStatus>(DEFAULT_ONNX_GATE);
  const [lastSyncSummary, setLastSyncSummary] = useState<SyncRunSummary | null>(null);
  const [lastWeatherSyncedAt, setLastWeatherSyncedAt] = useState<string | null>(null);

  const [apiBaseUrl, setApiBaseUrl] = useState<string | null>(null);
  const [sessionAccountId, setSessionAccountId] = useState<string | null>(null);
  const [sessionTenantId, setSessionTenantId] = useState<string | null>(null);
  const [sessionEmail, setSessionEmail] = useState<string | null>(null);
  const [sessionLoading, setSessionLoading] = useState(false);
  const [sessionError, setSessionError] = useState<string | null>(null);
  const [isAuthenticated, setIsAuthenticated] = useState(false);

  const isEffectivelyOnline = browserOnline && !simulatedOffline;

  const clearLocalSession = useCallback(() => {
    sessionStoreRef.current.clear();
    setIsAuthenticated(false);
    setSessionAccountId(null);
    setSessionTenantId(null);
    setSessionEmail(null);
    notifySwClearPrivateState();
  }, []);

  const apiClient = useMemo(() => {
    if (!apiBaseUrl) return null;
    try {
      return new GeobalApiClient({
        baseUrl: apiBaseUrl,
        session: sessionStoreRef.current,
        onSessionExpired: clearLocalSession
      });
    } catch {
      return null;
    }
  }, [apiBaseUrl, clearLocalSession]);

  const reloadFromStore = useCallback(
    async (store: OfflineStore, activeLocale: SupportedLocale) => {
      const [muts, fields, imgs, cachedPack, weather] = await Promise.all([
        store.listMutations(),
        store.listFieldDrafts(),
        store.listImageDrafts(),
        store.getKnowledgePack(activeLocale),
        store.getLatestWeatherSnapshot()
      ]);
      setMutations(muts);
      setLocalFields(fields);
      setImageDrafts(imgs);
      if (cachedPack) {
        setKnowledgePack(cachedPack);
      } else {
        const bundled = buildBundledOfflinePack(activeLocale);
        await store.putKnowledgePack(bundled);
        setKnowledgePack(bundled);
      }
      if (weather) {
        setLastWeatherSyncedAt(weather.retrievedAt);
      }
    },
    []
  );

  const signIn = useCallback(
    async (email: string, password: string): Promise<boolean> => {
      if (!apiClient) {
        setSessionError("API base URL is not configured; preview mode remains active.");
        return false;
      }
      setSessionLoading(true);
      setSessionError(null);
      try {
        const loginRes = await apiClient.login({ email: email.trim(), password });
        let accountId =
          typeof loginRes.user_id === "string"
            ? loginRes.user_id
            : null;
        let tenantId =
          typeof loginRes.organization_id === "string"
            ? loginRes.organization_id
            : null;
        let resolvedEmail = email.trim();
        try {
          const me = await apiClient.getMe();
          if (typeof me.id === "string") accountId = me.id;
          if (typeof me.email === "string") resolvedEmail = me.email;
          if (typeof me.organization_id === "string") tenantId = me.organization_id;
        } catch {
          // If /users/me fails right after login, keep verified token subject fallback if present.
        }
        setSessionAccountId(accountId ?? resolvedEmail);
        setSessionTenantId(tenantId);
        setSessionEmail(resolvedEmail);
        setIsAuthenticated(sessionStoreRef.current.isAuthenticated());
        return true;
      } catch (err) {
        clearLocalSession();
        if (err instanceof GeobalApiError) {
          setSessionError(
            err.status === 401 || err.status === 403
              ? "Unauthorized: invalid credentials or access denied."
              : err.message
          );
        } else {
          setSessionError("Unable to sign in right now. Service may be unavailable.");
        }
        return false;
      } finally {
        setSessionLoading(false);
      }
    },
    [apiClient, clearLocalSession]
  );

  const signOut = useCallback(async (): Promise<void> => {
    try {
      if (apiClient && sessionStoreRef.current.isAuthenticated()) {
        await apiClient.logout();
      }
    } catch {
      // Always clear in-memory session and notify SW even if server logout fails.
    } finally {
      clearLocalSession();
      setSessionError(null);
    }
  }, [apiClient, clearLocalSession]);

  const runSyncNow = useCallback(async (): Promise<SyncRunSummary> => {
    const store = storeRef.current;
    if (!store) {
      return {
        skippedOffline: true,
        skippedForeignAccount: 0,
        attempted: 0,
        synced: 0,
        conflicts: 0,
        failed: 0
      };
    }
    if (!apiBaseUrl) {
      const summary: SyncRunSummary = {
        skippedOffline: !isEffectivelyOnline,
        skippedForeignAccount: 0,
        attempted: 0,
        synced: 0,
        conflicts: 0,
        failed: 0
      };
      setLastSyncSummary(summary);
      return summary;
    }
    const transport = createFetchSyncTransport(apiBaseUrl, () =>
      sessionStoreRef.current.getToken()
    );
    const summary = await syncPendingMutations(store, transport, {
      isOnline: isEffectivelyOnline,
      requireAuth: true,
      hasAuthSession: sessionStoreRef.current.isAuthenticated(),
      activeAccountId: sessionAccountId,
      activeTenantId: sessionTenantId,
      onSessionExpired: clearLocalSession
    });
    setLastSyncSummary(summary);
    await reloadFromStore(store, locale);
    return summary;
  }, [
    apiBaseUrl,
    clearLocalSession,
    isEffectivelyOnline,
    locale,
    reloadFromStore,
    sessionAccountId,
    sessionTenantId
  ]);

  useEffect(() => {
    try {
      setApiBaseUrl(resolveRuntimeApiBaseUrl(process.env.NEXT_PUBLIC_API_URL));
    } catch (err) {
      setApiBaseUrl(null);
      setSessionError(err instanceof Error ? err.message : "Invalid API base URL.");
    }
  }, []);

  useEffect(() => {
    const store = createOfflineStore();
    storeRef.current = store;
    setStorageBackend(store.backend);
    setBrowserOnline(typeof navigator !== "undefined" ? navigator.onLine : true);
    setOnnxGate(
      evaluateOnDeviceOnnxGate({
        webAssemblyAvailable: isWebAssemblyAvailable(),
        validatedManifest: null
      })
    );

    void reloadFromStore(store, locale);
    void registerServiceWorkerAndBackgroundSync().then((res) => setSwStatus(res));
  }, [locale, reloadFromStore]);

  useEffect(() => {
    const handleOnline = () => {
      setBrowserOnline(true);
      void runSyncNow();
    };
    const handleOffline = () => setBrowserOnline(false);
    const handleSwMessage = (event: MessageEvent) => {
      const data: unknown = event.data;
      if (
        data &&
        typeof data === "object" &&
        "type" in data &&
        (data as { type?: unknown }).type === "GEOBAL_TRIGGER_SYNC"
      ) {
        void runSyncNow();
      }
    };

    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.addEventListener("message", handleSwMessage);
    }
    return () => {
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
      if ("serviceWorker" in navigator) {
        navigator.serviceWorker.removeEventListener("message", handleSwMessage);
      }
    };
  }, [runSyncNow]);

  const queueFieldDraft = useCallback(
    async (input: { name: string; crop: CropCode; areaHa?: number }) => {
      const store = storeRef.current;
      if (!store) return;
      const now = new Date().toISOString();
      const id = `local-field-${Date.now().toString(36)}`;
      const fieldRecord: FieldRecord = {
        id,
        farmId: "local-draft-farm",
        farmName: "Local Offline Draft",
        name: input.name.trim(),
        crop: input.crop,
        variety: "Pending sync",
        areaHa: input.areaHa ?? 1.0,
        stageLabel: "Draft (Offline)",
        plantingDate: now.slice(0, 10),
        geometryType: "Point",
        lastNdvi: null,
        cloudCoverPct: null,
        isSimulated: false
      };
      await store.putFieldDraft(fieldRecord);
      await enqueueOfflineMutation(store, {
        kind: "FIELD_DRAFT_CREATE",
        endpoint: "/api/v1/fields/",
        label: `New field draft: ${fieldRecord.name} (${fieldRecord.crop})`,
        ownerAccountId: sessionAccountId,
        ownerTenantId: sessionTenantId,
        payload: {
          name: fieldRecord.name,
          crop_code: fieldRecord.crop,
          client_local_id: id
        }
      });
      await reloadFromStore(store, locale);
    },
    [locale, reloadFromStore, sessionAccountId, sessionTenantId]
  );

  const queueObservationCapture = useCallback(
    async (draft: LocalImageDraftRecord) => {
      const store = storeRef.current;
      if (!store) return;
      await store.putImageDraft(draft);
      await enqueueOfflineMutation(store, {
        kind: "OBSERVATION_CREATE",
        endpoint: "/api/v1/crop-health/observations",
        label: `Crop photo draft: ${draft.fileName} (${Math.max(1, Math.round(draft.compressedBytes / 1024))} KB)`,
        ownerAccountId: sessionAccountId,
        ownerTenantId: sessionTenantId,
        payload: {
          crop_code: draft.cropCode,
          file_name: draft.fileName,
          mime_type: draft.mimeType,
          compressed_bytes: draft.compressedBytes,
          local_image_id: draft.id
        }
      });
      await reloadFromStore(store, locale);
    },
    [locale, reloadFromStore, sessionAccountId, sessionTenantId]
  );

  const queueAdvisorQuestion = useCallback(
    async (question: string, cropCode: CropCode) => {
      const store = storeRef.current;
      if (!store) return;
      await enqueueOfflineMutation(store, {
        kind: "ADVISOR_MESSAGE",
        endpoint: "/api/v1/advisor/sessions",
        label: `Advisory question (${cropCode}): ${question.slice(0, 48)}`,
        ownerAccountId: sessionAccountId,
        ownerTenantId: sessionTenantId,
        payload: {
          message: question.trim(),
          crop_code: cropCode,
          language_code: locale
        }
      });
      await reloadFromStore(store, locale);
    },
    [locale, reloadFromStore, sessionAccountId, sessionTenantId]
  );

  const resolveConflict = useCallback(
    async (mutationId: string, strategy: ConflictResolutionStrategy) => {
      const store = storeRef.current;
      if (!store) return;
      await resolveMutationConflict(store, mutationId, strategy);
      await reloadFromStore(store, locale);
    },
    [locale, reloadFromStore]
  );

  const injectDemoConflict = useCallback(async () => {
    const store = storeRef.current;
    if (!store) return;
    const now = new Date().toISOString();
    const record = await enqueueOfflineMutation(store, {
      kind: "FIELD_DRAFT_CREATE",
      endpoint: "/api/v1/fields/",
      label: "SIMULATED conflict: East Ridge Maize Block area update",
      ownerAccountId: sessionAccountId,
      ownerTenantId: sessionTenantId,
      payload: { name: "East Ridge Maize Block", area_ha: 2.4, simulated_demo: true }
    });
    await store.putMutation({
      ...record,
      state: "CONFLICT",
      attempts: 1,
      updatedAt: now,
      conflictReason: "Server record was modified by an extension officer (area_ha: 2.1 vs 2.4).",
      lastError: "HTTP 409 Conflict (simulated local demo)",
      serverSnapshot: { name: "East Ridge Maize Block", area_ha: 2.1, updated_at: now }
    });
    await reloadFromStore(store, locale);
  }, [locale, reloadFromStore, sessionAccountId, sessionTenantId]);

  const refreshKnowledgePack = useCallback(
    async (targetLocale: SupportedLocale) => {
      const store = storeRef.current;
      if (!store) return;
      const bundled = buildBundledOfflinePack(targetLocale);
      await store.putKnowledgePack(bundled);
      setKnowledgePack(bundled);
    },
    []
  );

  const toggleSimulatedOffline = useCallback(() => {
    setSimulatedOffline((prev) => !prev);
  }, []);

  const overallSyncStatus = useMemo(
    () => deriveOverallSyncStatus({ isOnline: isEffectivelyOnline, mutations }),
    [isEffectivelyOnline, mutations]
  );

  const value = useMemo<OfflineContextValue>(
    () => ({
      storageBackend,
      browserOnline,
      simulatedOffline,
      isEffectivelyOnline,
      overallSyncStatus,
      mutations,
      localFields,
      imageDrafts,
      knowledgePack,
      swStatus,
      onnxGate,
      lastSyncSummary,
      lastWeatherSyncedAt,
      apiConfigured: Boolean(apiBaseUrl && apiClient),
      apiBaseUrl,
      apiClient,
      isAuthenticated,
      sessionAccountId,
      sessionTenantId,
      sessionEmail,
      sessionLoading,
      sessionError,
      signIn,
      signOut,
      toggleSimulatedOffline,
      queueFieldDraft,
      queueObservationCapture,
      queueAdvisorQuestion,
      runSyncNow,
      resolveConflict,
      injectDemoConflict,
      refreshKnowledgePack
    }),
    [
      storageBackend,
      browserOnline,
      simulatedOffline,
      isEffectivelyOnline,
      overallSyncStatus,
      mutations,
      localFields,
      imageDrafts,
      knowledgePack,
      swStatus,
      onnxGate,
      lastSyncSummary,
      lastWeatherSyncedAt,
      apiBaseUrl,
      apiClient,
      isAuthenticated,
      sessionAccountId,
      sessionTenantId,
      sessionEmail,
      sessionLoading,
      sessionError,
      signIn,
      signOut,
      toggleSimulatedOffline,
      queueFieldDraft,
      queueObservationCapture,
      queueAdvisorQuestion,
      runSyncNow,
      resolveConflict,
      injectDemoConflict,
      refreshKnowledgePack
    ]
  );

  return <OfflineContext.Provider value={value}>{children}</OfflineContext.Provider>;
}

export function useOffline(): OfflineContextValue {
  const ctx = useContext(OfflineContext);
  if (!ctx) {
    throw new Error("useOffline must be used inside <OfflineProvider>.");
  }
  return ctx;
}
