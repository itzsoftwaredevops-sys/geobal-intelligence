"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { ChevronDown, ChevronUp } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import {
  GeobalApiClient,
  GeobalApiError,
  InMemorySessionStore,
  resolveRuntimeApiBaseUrl,
  type UiPreviewState
} from "@geobal/shared-types";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorState,
  Input,
  LoadingSkeleton,
  MetricCard,
  NdviTrendChart,
  SeverityBarChart,
  SimulatedBadge
} from "@geobal/ui";
import { OperationsShell } from "../components/OperationsShell";
import {
  SIMULATED_NDVI_SERIES,
  SIMULATED_OBSERVATIONS,
  SIMULATED_REGISTRY_FIELDS
} from "../lib/demoData";

type LiveQueueStatus =
  | "signed_out"
  | "loading"
  | "no_records"
  | "unauthorized"
  | "unavailable"
  | "actual_data";

interface QueueItemSummary {
  id: string;
  field_name?: string;
  farm_name?: string;
  assessment_status?: string;
  severity_level?: string;
  observed_at?: string;
}

export default function OperationsOverviewPage() {
  const { t } = useTranslation();
  const tRef = useRef(t);
  tRef.current = t;
  const [viewMode, setViewMode] = useState<UiPreviewState>("ready");
  const [demoControlsOpen, setDemoControlsOpen] = useState(false);
  const demoToggleRef = useRef<HTMLButtonElement | null>(null);
  const sessionRef = useRef(new InMemorySessionStore());
  const [apiBaseUrl, setApiBaseUrl] = useState<string | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [authEmail, setAuthEmail] = useState<string | null>(null);
  const [queueStatus, setQueueStatus] = useState<LiveQueueStatus>("signed_out");
  const [queueError, setQueueError] = useState<string | null>(null);
  const [liveQueue, setLiveQueue] = useState<QueueItemSummary[]>([]);

  useEffect(() => {
    try {
      setApiBaseUrl(resolveRuntimeApiBaseUrl(process.env.NEXT_PUBLIC_API_URL));
    } catch {
      setApiBaseUrl(null);
    }
  }, []);

  useEffect(() => {
    if (!demoControlsOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setDemoControlsOpen(false);
        demoToggleRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [demoControlsOpen]);

  const apiClient = useMemo(() => {
    if (!apiBaseUrl) return null;
    try {
      return new GeobalApiClient({
        baseUrl: apiBaseUrl,
        session: sessionRef.current,
        onSessionExpired: () => {
          setAuthEmail(null);
          setQueueStatus("unauthorized");
          setQueueError(tRef.current.operations.sessionExpiredError);
        }
      });
    } catch {
      return null;
    }
  }, [apiBaseUrl]);

  const loadAuthorizedQueue = async (client: GeobalApiClient) => {
    setQueueStatus("loading");
    setQueueError(null);
    try {
      const res = await client.listReviewQueue(1, 25);
      const items = Array.isArray(res.data) ? (res.data as QueueItemSummary[]) : [];
      setLiveQueue(items);
      setQueueStatus(items.length === 0 ? "no_records" : "actual_data");
    } catch (err) {
      if (err instanceof GeobalApiError && (err.status === 401 || err.status === 403)) {
        setQueueStatus("unauthorized");
        setQueueError(tRef.current.operations.unauthorizedQueueError);
        return;
      }
      setQueueStatus("unavailable");
      setQueueError(err instanceof Error ? err.message : tRef.current.operations.apiUnavailableError);
    }
  };

  const handleSignIn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!apiClient) return;
    setQueueStatus("loading");
    setQueueError(null);
    try {
      await apiClient.login({ email: email.trim(), password });
      setAuthEmail(email.trim());
      setPassword("");
      await loadAuthorizedQueue(apiClient);
    } catch (err) {
      setAuthEmail(null);
      setQueueStatus(
        err instanceof GeobalApiError && (err.status === 401 || err.status === 403)
          ? "unauthorized"
          : "unavailable"
      );
      setQueueError(err instanceof Error ? err.message : tRef.current.operations.authFailedError);
    }
  };

  const handleSignOut = async () => {
    try {
      if (apiClient && sessionRef.current.isAuthenticated()) {
        await apiClient.logout();
      }
    } finally {
      sessionRef.current.clear();
      setAuthEmail(null);
      setLiveQueue([]);
      setQueueStatus("signed_out");
      setQueueError(null);
    }
  };

  const modeLabelMap: Record<UiPreviewState, string> = {
    ready: t.operations.modeDemo,
    empty: t.operations.modeEmpty,
    loading: t.operations.modeLoading,
    error: t.operations.modeError
  };

  return (
    <OperationsShell
      pageTitle={t.nav.overview}
      showSimulatedBanner={queueStatus !== "actual_data" && viewMode === "ready"}
      headerActions={
        viewMode !== "ready" ? (
          <Badge variant="warning">{modeLabelMap[viewMode]}</Badge>
        ) : undefined
      }
    >
      <div className="flex flex-col gap-6">
      {viewMode === "loading" && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
          <LoadingSkeleton variant="card" />
          <LoadingSkeleton variant="card" />
          <LoadingSkeleton variant="card" />
          <LoadingSkeleton variant="card" />
          <LoadingSkeleton variant="chart" className="md:col-span-4" />
        </div>
      )}

      {viewMode === "error" && (
        <ErrorState
          message={t.operations.previewErrorMessage}
          requestId="req-ops-preview-402"
          onRetry={() => setViewMode("ready")}
        />
      )}

      {viewMode === "empty" && (
        <EmptyState
          title={t.common.emptyTitle}
          description={t.common.emptyDescription}
        />
      )}

      {viewMode === "ready" && (
        <div className="flex flex-col gap-6">
          <Card className="border-t-2 border-t-[#10382F]">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle>{t.operations.signInTitle}</CardTitle>
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge variant="neutral">{t.operations.feedsInactive}</Badge>
                  <Badge variant={queueStatus === "actual_data" ? "healthy" : "info"}>
                    {queueStatus === "actual_data"
                      ? t.operations.statusActualData
                      : queueStatus === "loading"
                        ? t.operations.statusLoading
                        : queueStatus === "no_records"
                          ? t.operations.statusNoRecords
                          : queueStatus === "unauthorized"
                            ? t.operations.statusUnauthorized
                            : queueStatus === "unavailable"
                              ? t.operations.statusUnavailable
                              : apiClient
                                ? t.operations.statusSignedOut
                                : t.operations.statusPreviewOnly}
                  </Badge>
                </div>
              </div>
              <CardDescription>{t.operations.signInDescription}</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              {!authEmail ? (
                <form
                  onSubmit={(e) => void handleSignIn(e)}
                  className="grid grid-cols-1 gap-3 sm:grid-cols-3 sm:items-end"
                >
                  <Input
                    label={t.operations.emailLabel}
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="agronomist@example.invalid"
                    required
                  />
                  <Input
                    label={t.operations.passwordLabel}
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                  />
                  <Button type="submit" size="sm" disabled={!apiClient || queueStatus === "loading"}>
                    {queueStatus === "loading" ? t.operations.loadingButton : t.operations.signInButton}
                  </Button>
                </form>
              ) : (
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-ink-secondary">
                  <span>
                    {t.operations.signedInAs} <strong className="text-ink-primary">{authEmail}</strong>
                  </span>
                  <Button size="sm" variant="outline" onClick={() => void handleSignOut()}>
                    {t.operations.signOutButton}
                  </Button>
                </div>
              )}
              {queueError && (
                <p role="alert" className="text-xs font-medium text-status-danger">
                  {queueError}
                </p>
              )}
              {queueStatus === "actual_data" && (
                <div className="flex flex-col gap-2">
                  {liveQueue.map((item) => (
                    <div
                      key={item.id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-input border border-border-subtle p-3 text-sm"
                    >
                      <div>
                        <p className="font-semibold text-ink-primary">
                          {item.field_name ?? t.operations.defaultField} — {item.farm_name ?? t.operations.defaultFarm}
                        </p>
                        <p className="text-xs text-ink-secondary">
                          {item.severity_level ?? "—"} · {item.observed_at ?? ""}
                        </p>
                      </div>
                      <Badge variant="healthy">{item.assessment_status ?? "AUTHORIZED"}</Badge>
                    </div>
                  ))}
                </div>
              )}
              {queueStatus === "no_records" && (
                <EmptyState
                  title={t.operations.noPendingTitle}
                  description={t.operations.noPendingDescription}
                />
              )}
            </CardContent>
          </Card>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <MetricCard
              label={t.operations.metricRegisteredFields}
              value={queueStatus === "actual_data" ? "—" : SIMULATED_REGISTRY_FIELDS.length}
              sublabel={queueStatus === "actual_data" ? t.operations.seeFarmsTab : t.operations.sampleDataPreview}
              provenance={queueStatus === "actual_data" ? "OBSERVED" : "SIMULATED"}
            />
            <MetricCard
              label={t.operations.metricPendingReviews}
              value={queueStatus === "actual_data" ? liveQueue.length : SIMULATED_OBSERVATIONS.length}
              sublabel={queueStatus === "actual_data" ? t.operations.statusActualData : t.operations.sampleDataPreview}
              provenance={queueStatus === "actual_data" ? "OBSERVED" : "SIMULATED"}
            />
            <MetricCard
              label={t.operations.metricCropVisionStatus}
              value="NOT_TRAINED"
              sublabel={t.operations.honestBaseline}
              provenance="OBSERVED"
            />
            <MetricCard
              label={t.operations.metricCloudMaskedScenes}
              value={SIMULATED_NDVI_SERIES.filter((p) => p.cloudMasked).length}
              sublabel={t.operations.satelliteFeedInactiveSample}
              provenance="SIMULATED"
            />
          </div>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
            <div className="xl:col-span-2">
              <NdviTrendChart
                title={t.operations.ndviChartTitle}
                subtitle={t.operations.ndviChartSubtitle}
                points={SIMULATED_NDVI_SERIES}
                isSimulated
              />
            </div>
            <SeverityBarChart
              title={t.operations.severityChartTitle}
              subtitle={t.operations.severityChartSubtitle}
              isSimulated
              data={[
                { label: t.charts.severityLow, count: 1, tone: "healthy" },
                { label: t.charts.severityModerate, count: 1, tone: "warning" },
                { label: t.charts.severityHigh, count: 1, tone: "danger" }
              ]}
            />
          </div>

          <Card>
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <CardTitle>{t.operations.recentQueueTitle}</CardTitle>
              <Link href="/surveillance" className="text-sm font-medium text-brand-primary hover:underline">
                {t.operations.openWorkbench}
              </Link>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              {SIMULATED_OBSERVATIONS.map((obs) => (
                <div
                  key={obs.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-input border border-border-subtle p-3 text-sm"
                >
                  <div>
                    <p className="font-semibold text-ink-primary">
                      {obs.fieldName} — {obs.farmName}
                    </p>
                    <p className="text-xs text-ink-secondary">
                      {t.crops[obs.crop]} · {obs.region} · {obs.observedAt}
                    </p>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Badge variant="warning">{obs.diagnosisStatus}</Badge>
                    <SimulatedBadge />
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      )}

        {/* Collapsible Demo Controls Disclosure (collapsed by default, Escape closes and returns focus) */}
        <div className="rounded-card border border-border-subtle bg-surface">
          <button
            ref={demoToggleRef}
            type="button"
            aria-expanded={demoControlsOpen}
            aria-controls="ops-demo-controls"
            onClick={() => setDemoControlsOpen((prev) => !prev)}
            className="flex min-h-[44px] w-full items-center justify-between gap-2 px-4 py-2.5 text-left text-xs font-semibold text-ink-secondary hover:text-ink-primary focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-primary"
          >
            <span className="flex items-center gap-2">
              <span>{t.preview.demoControls}</span>
              {viewMode !== "ready" && <Badge variant="warning">{modeLabelMap[viewMode]}</Badge>}
            </span>
            {demoControlsOpen ? (
              <ChevronUp className="h-4 w-4 shrink-0" aria-hidden="true" />
            ) : (
              <ChevronDown className="h-4 w-4 shrink-0" aria-hidden="true" />
            )}
          </button>
          {demoControlsOpen && (
            <div
              id="ops-demo-controls"
              role="group"
              aria-label={t.preview.demoControls}
              className="flex flex-wrap items-center gap-2 border-t border-border-subtle p-3 text-xs"
            >
              <Button size="sm" variant={viewMode === "ready" ? "primary" : "outline"} aria-pressed={viewMode === "ready"} onClick={() => setViewMode("ready")}>
                {t.operations.modeDemo}
              </Button>
              <Button size="sm" variant={viewMode === "empty" ? "primary" : "outline"} aria-pressed={viewMode === "empty"} onClick={() => setViewMode("empty")}>
                {t.operations.modeEmpty}
              </Button>
              <Button size="sm" variant={viewMode === "loading" ? "primary" : "outline"} aria-pressed={viewMode === "loading"} onClick={() => setViewMode("loading")}>
                {t.operations.modeLoading}
              </Button>
              <Button size="sm" variant={viewMode === "error" ? "primary" : "outline"} aria-pressed={viewMode === "error"} onClick={() => setViewMode("error")}>
                {t.operations.modeError}
              </Button>
            </div>
          )}
        </div>
      </div>
    </OperationsShell>
  );
}
