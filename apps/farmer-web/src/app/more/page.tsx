"use client";

import React, { useState } from "react";
import Link from "next/link";
import { ArrowUpRight, RefreshCw } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import { GeobalApiError, type OfflineMutationState } from "@geobal/shared-types";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Input,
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
    apiConfigured,
    apiClient,
    isAuthenticated,
    sessionEmail,
    sessionAccountId,
    sessionLoading,
    sessionError,
    signIn,
    signOut,
    runSyncNow,
    resolveConflict,
    injectDemoConflict
  } = useOffline();
  const [syncing, setSyncing] = useState(false);
  const [emailInput, setEmailInput] = useState("");
  const [passwordInput, setPasswordInput] = useState("");
  const [privacyStatus, setPrivacyStatus] = useState<string | null>(null);
  const [privacyError, setPrivacyError] = useState<string | null>(null);
  const [deleteConfirm, setDeleteConfirm] = useState("");

  const handleSync = async () => {
    setSyncing(true);
    try {
      await runSyncNow();
    } finally {
      setSyncing(false);
    }
  };

  const handleSignIn = async (e: React.FormEvent) => {
    e.preventDefault();
    setPrivacyStatus(null);
    setPrivacyError(null);
    const ok = await signIn(emailInput, passwordInput);
    if (ok) {
      setPasswordInput("");
    }
  };

  const handleExport = async () => {
    if (!apiClient || !isAuthenticated) return;
    setPrivacyStatus("Exporting account data...");
    setPrivacyError(null);
    try {
      const res = await apiClient.exportMe();
      setPrivacyStatus(
        `Account export received (no-store): ${Object.keys(res).length} top-level field(s).`
      );
    } catch (err) {
      setPrivacyStatus(null);
      setPrivacyError(
        err instanceof GeobalApiError ? err.message : "Unable to export account data."
      );
    }
  };

  const handleDeletion = async () => {
    if (!apiClient || !isAuthenticated) return;
    setPrivacyStatus(null);
    setPrivacyError(null);
    try {
      await apiClient.requestAccountDeletion(deleteConfirm.trim());
      setPrivacyStatus("Account deletion request submitted.");
      setDeleteConfirm("");
    } catch (err) {
      setPrivacyError(
        err instanceof Error ? err.message : "Unable to submit deletion request."
      );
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
              Persisted in {storageBackend} with per-mutation Idempotency-Key, owner-account binding,
              and manual conflict resolution.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            {lastSyncSummary && (
              <p role="status" className="text-xs text-ink-secondary tabular-nums">
                Last sync: {lastSyncSummary.synced} synced · {lastSyncSummary.conflicts} conflicts ·{" "}
                {lastSyncSummary.failed} failed
                {lastSyncSummary.skippedForeignAccount > 0
                  ? ` · ${lastSyncSummary.skippedForeignAccount} skipped (different account)`
                  : ""}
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
                        {item.ownerAccountId ? ` · Owner: ${item.ownerAccountId}` : ""}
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
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle>Account &amp; Privacy Lifecycle</CardTitle>
              <Badge variant={isAuthenticated ? "healthy" : "info"}>
                {isAuthenticated
                  ? "Actual authorized data"
                  : sessionLoading
                    ? "Loading"
                    : apiConfigured
                      ? "Signed out"
                      : "Preview only"}
              </Badge>
            </div>
            <CardDescription>
              Server-enforced account access, export, and request-based deletion controls keep
              bearer credentials strictly in memory (never in localStorage or Service Worker caches).
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-3 text-xs text-ink-secondary">
            {!isAuthenticated ? (
              <form onSubmit={(e) => void handleSignIn(e)} className="flex flex-col gap-2">
                <Input
                  label="Email"
                  type="email"
                  value={emailInput}
                  onChange={(e) => setEmailInput(e.target.value)}
                  placeholder="farmer@example.invalid"
                  required
                />
                <Input
                  label="Password"
                  type="password"
                  value={passwordInput}
                  onChange={(e) => setPasswordInput(e.target.value)}
                  required
                />
                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    size="sm"
                    type="submit"
                    disabled={sessionLoading || !apiConfigured}
                  >
                    {sessionLoading ? "Signing in..." : "Sign In"}
                  </Button>
                  {!apiConfigured && (
                    <span>Preview only — configure API URL to authenticate.</span>
                  )}
                </div>
              </form>
            ) : (
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-input border border-border-subtle bg-canvas p-2.5">
                <span>
                  Authenticated as <strong className="text-ink-primary">{sessionEmail}</strong> (
                  {sessionAccountId})
                </span>
                <Button size="sm" variant="outline" onClick={() => void signOut()}>
                  Sign Out
                </Button>
              </div>
            )}

            {sessionError && (
              <p role="alert" className="text-xs font-medium text-status-danger">
                {sessionError}
              </p>
            )}
            {privacyStatus && (
              <p role="status" className="text-xs font-medium text-status-healthy">
                {privacyStatus}
              </p>
            )}
            {privacyError && (
              <p role="alert" className="text-xs font-medium text-status-danger">
                {privacyError}
              </p>
            )}

            <p>
              <strong className="text-ink-primary">Profile:</strong>{" "}
              <code>GET/PATCH /api/v1/users/me</code> ·{" "}
              <strong className="text-ink-primary">Data Export:</strong>{" "}
              <code>GET /api/v1/users/me/export</code> (<code>Cache-Control: no-store</code>) ·{" "}
              <strong className="text-ink-primary">Deletion:</strong>{" "}
              <code>DELETE /api/v1/users/me</code> (<code>X-Confirm-Deletion: CONFIRM_DELETE_ACCOUNT</code>)
            </p>

            {isAuthenticated && (
              <Input
                label="Deletion confirmation token (type CONFIRM_DELETE_ACCOUNT)"
                value={deleteConfirm}
                onChange={(e) => setDeleteConfirm(e.target.value)}
                placeholder="CONFIRM_DELETE_ACCOUNT"
              />
            )}

            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                variant="outline"
                disabled={!isAuthenticated}
                onClick={() => void handleExport()}
              >
                {isAuthenticated ? "Export Account Data" : "Export Account Data (Sign In Required)"}
              </Button>
              <Button
                size="sm"
                variant="danger"
                disabled={!isAuthenticated || deleteConfirm.trim() !== "CONFIRM_DELETE_ACCOUNT"}
                onClick={() => void handleDeletion()}
              >
                {isAuthenticated
                  ? "Request Account Deletion"
                  : "Request Account Deletion (Sign In Required)"}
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
            <div className="pt-2 border-t border-border-subtle">
              <Link
                href="/discover"
                className="inline-flex items-center gap-1.5 font-semibold text-brand-primary hover:underline"
              >
                <span>Open product overview &amp; synthetic demo</span>
                <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </div>
          </CardContent>
        </Card>
      </div>
    </FarmerShell>
  );
}
