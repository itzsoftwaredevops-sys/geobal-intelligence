"use client";

import React, { useState } from "react";
import { RefreshCw } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import type { OfflineMutationState } from "@geobal/shared-types";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  LanguageSwitcher,
  OfflineStaleBanner,
  ThemeToggle
} from "@geobal/ui";
import { FarmerShell } from "@/components/FarmerShell";
import { useOffline } from "@/components/OfflineProvider";

function stateBadgeVariant(
  state: OfflineMutationState
): "healthy" | "warning" | "danger" | "neutral" | "info" {
  switch (state) {
    case "SYNCED":
      return "healthy";
    case "PENDING":
    case "SYNCING":
      return "warning";
    case "CONFLICT":
    case "FAILED":
      return "danger";
    case "DISCARDED":
      return "neutral";
    default:
      return "info";
  }
}

export default function FarmerMorePage() {
  const { t } = useTranslation();
  const {
    storageBackend,
    isEffectivelyOnline,
    simulatedOffline,
    toggleSimulatedOffline,
    mutations,
    localFields,
    imageDrafts,
    swStatus,
    onnxGate,
    lastSyncSummary,
    lastWeatherSyncedAt,
    runSyncNow,
    resolveConflict,
    injectDemoConflict
  } = useOffline();
  const [syncing, setSyncing] = useState(false);

  const handleSync = async () => {
    setSyncing(true);
    try {
      await runSyncNow();
    } finally {
      setSyncing(false);
    }
  };

  return (
    <FarmerShell pageTitle={t.nav.more} showSimulatedBanner={false}>
      <div className="flex flex-col gap-4">
        {!isEffectivelyOnline && (
          <OfflineStaleBanner
            lastUpdated={lastWeatherSyncedAt ?? "No cached live weather timestamp"}
          />
        )}

        <Card>
          <CardHeader>
            <CardTitle>Preferences</CardTitle>
            <CardDescription>
              Language and display theme are saved locally in your browser.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <span className="text-sm font-medium text-ink-primary">{t.common.language}</span>
              <LanguageSwitcher id="more-locale-select" />
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Button
                size="sm"
                variant={simulatedOffline ? "secondary" : "outline"}
                onClick={toggleSimulatedOffline}
              >
                {simulatedOffline ? "Go Online (Preview)" : t.preview.offlineToggle}
              </Button>
              <ThemeToggle />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle>Offline Sync Queue</CardTitle>
              <div className="flex flex-wrap items-center gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => void injectDemoConflict()}
                >
                  Simulate Conflict
                </Button>
                <Button
                  size="sm"
                  variant="primary"
                  disabled={syncing || !isEffectivelyOnline}
                  onClick={() => void handleSync()}
                >
                  <RefreshCw className="h-4 w-4" aria-hidden="true" />
                  {syncing ? "Syncing..." : "Sync Now"}
                </Button>
              </div>
            </div>
            <CardDescription>
              Persisted in {storageBackend} with per-mutation Idempotency-Key and manual conflict
              resolution.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            {lastSyncSummary && (
              <p role="status" className="text-xs text-ink-secondary tabular-nums">
                Last sync: {lastSyncSummary.synced} synced · {lastSyncSummary.conflicts} conflicts ·{" "}
                {lastSyncSummary.failed} failed
                {lastSyncSummary.skippedOffline ? " (skipped while offline)." : "."}
              </p>
            )}

            {mutations.length === 0 ? (
              <p className="rounded-input border border-dashed border-border-subtle p-4 text-center text-sm text-ink-secondary">
                Queue is empty. Add a field draft, scan a leaf photo, or ask AgroAdvisor offline.
              </p>
            ) : (
              mutations.map((item) => (
                <div
                  key={item.id}
                  className="flex flex-col gap-2 rounded-input border border-border-subtle p-3 text-sm"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="font-medium text-ink-primary">{item.label}</p>
                      <p className="text-xs text-ink-secondary tabular-nums">
                        {item.endpoint} · Attempts: {item.attempts}/{item.maxAttempts} · Key:{" "}
                        {item.idempotencyKey.slice(0, 18)}…
                      </p>
                    </div>
                    <Badge variant={stateBadgeVariant(item.state)}>{item.state}</Badge>
                  </div>

                  {item.lastError && (
                    <p className="text-xs text-status-danger">{item.lastError}</p>
                  )}

                  {item.state === "CONFLICT" && (
                    <div className="flex flex-col gap-2 rounded-input bg-subtle p-2.5 text-xs">
                      <p className="font-medium text-ink-primary">
                        Conflict: {item.conflictReason ?? "Server record diverged from local draft."}
                      </p>
                      <div className="flex flex-wrap gap-2">
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => void resolveConflict(item.id, "KEEP_SERVER")}
                        >
                          Keep Server
                        </Button>
                        <Button
                          size="sm"
                          variant="primary"
                          onClick={() => void resolveConflict(item.id, "KEEP_CLIENT_RETRY")}
                        >
                          Retry Client
                        </Button>
                        <Button
                          size="sm"
                          variant="danger"
                          onClick={() => void resolveConflict(item.id, "DISCARD_LOCAL")}
                        >
                          Discard Local
                        </Button>
                      </div>
                    </div>
                  )}
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Account &amp; Privacy Lifecycle</CardTitle>
            <CardDescription>
              Server-enforced account access, export, and request-based deletion controls require
              an active authenticated API session.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-3 text-xs text-ink-secondary">
            <p>
              <strong className="text-ink-primary">Profile:</strong>{" "}
              <code>GET/PATCH /api/v1/users/me</code> — Bearer credentials remain in memory only
              (never stored in <code>localStorage</code> or Service Worker caches).
            </p>
            <p>
              <strong className="text-ink-primary">Data Export:</strong>{" "}
              <code>GET /api/v1/users/me/export</code> — Returned with{" "}
              <code>Cache-Control: no-store</code>.
            </p>
            <p>
              <strong className="text-ink-primary">Deletion Request:</strong>{" "}
              <code>DELETE /api/v1/users/me</code> — Request-based privacy erasure requiring
              explicit <code>X-Confirm-Deletion: CONFIRM_DELETE_ACCOUNT</code> confirmation.
            </p>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="outline" disabled>
                Export Account Data (Sign In Required)
              </Button>
              <Button size="sm" variant="danger" disabled>
                Request Account Deletion (Sign In Required)
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Offline Device Diagnostics</CardTitle>
            <CardDescription>
              Service Worker, local storage, and on-device ONNX eligibility status.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-2 text-xs text-ink-secondary tabular-nums">
            <p>
              <strong className="text-ink-primary">Service Worker:</strong> {swStatus.message}
            </p>
            <p>
              <strong className="text-ink-primary">Local Storage ({storageBackend}):</strong>{" "}
              {localFields.length} field draft(s) · {imageDrafts.length} compressed photo(s) ·{" "}
              {mutations.length} queued mutation(s)
            </p>
            <p>
              <strong className="text-ink-primary">On-Device ONNX Gate:</strong> {onnxGate.status} —{" "}
              {onnxGate.reason}
            </p>
          </CardContent>
        </Card>
      </div>
    </FarmerShell>
  );
}
