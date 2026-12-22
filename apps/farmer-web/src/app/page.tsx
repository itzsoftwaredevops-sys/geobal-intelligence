"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Camera, CloudRain, Sprout } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import type { UiPreviewState } from "@geobal/shared-types";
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
  LoadingSkeleton,
  MetricCard,
  OfflineStaleBanner,
  SimulatedBadge
} from "@geobal/ui";
import { FarmerShell } from "@/components/FarmerShell";
import { useOffline } from "@/components/OfflineProvider";
import { SIMULATED_ALERTS, SIMULATED_FIELDS } from "@/lib/demoData";

export default function FarmerHomePage() {
  const { t } = useTranslation();
  const {
    isEffectivelyOnline,
    simulatedOffline,
    toggleSimulatedOffline,
    mutations,
    localFields,
    lastWeatherSyncedAt
  } = useOffline();
  const [viewMode, setViewMode] = useState<UiPreviewState>("ready");

  const isDemo = viewMode === "ready";
  const pendingCount = mutations.filter(
    (m) => m.state === "PENDING" || m.state === "FAILED" || m.state === "CONFLICT"
  ).length;

  return (
    <FarmerShell pageTitle={t.nav.home} showSimulatedBanner={isDemo}>
      <div className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center gap-2 rounded-card border border-border-subtle bg-surface p-2.5 text-xs">
          <span className="font-semibold text-ink-secondary">Preview:</span>
          <Button
            size="sm"
            variant={viewMode === "ready" ? "primary" : "outline"}
            onClick={() => setViewMode("ready")}
          >
            {t.preview.demoMode}
          </Button>
          <Button
            size="sm"
            variant={viewMode === "empty" ? "primary" : "outline"}
            onClick={() => setViewMode("empty")}
          >
            {t.preview.baselineEmpty}
          </Button>
          <Button
            size="sm"
            variant={viewMode === "loading" ? "primary" : "outline"}
            onClick={() => setViewMode("loading")}
          >
            {t.preview.loadingState}
          </Button>
          <Button
            size="sm"
            variant={viewMode === "error" ? "primary" : "outline"}
            onClick={() => setViewMode("error")}
          >
            {t.preview.errorState}
          </Button>
          <Button
            size="sm"
            variant={simulatedOffline ? "secondary" : "outline"}
            onClick={toggleSimulatedOffline}
          >
            {t.preview.offlineToggle}
          </Button>
        </div>

        {!isEffectivelyOnline && (
          <OfflineStaleBanner
            lastUpdated={lastWeatherSyncedAt ?? "No cached live weather timestamp"}
          />
        )}

        {pendingCount > 0 && (
          <Card className="border-status-warning/40 bg-subtle">
            <CardContent className="flex flex-wrap items-center justify-between gap-2 p-3 text-sm">
              <span className="font-medium text-ink-primary">
                {pendingCount} queued offline item(s) waiting for sync or review.
              </span>
              <Link href="/more" className="text-xs font-semibold text-brand-primary hover:underline">
                Open Sync Queue
              </Link>
            </CardContent>
          </Card>
        )}

        {viewMode === "loading" && (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <LoadingSkeleton variant="card" />
            <LoadingSkeleton variant="card" />
            <LoadingSkeleton variant="table" className="sm:col-span-2" />
          </div>
        )}

        {viewMode === "error" && (
          <ErrorState
            message="Could not reach GEOBAL API (/api/v1). Offline queue remains active."
            requestId="req-preview-0001"
            onRetry={() => setViewMode("ready")}
          />
        )}

        {viewMode === "empty" && (
          <EmptyState
            icon={<Sprout className="h-6 w-6" aria-hidden="true" />}
            title={t.common.emptyTitle}
            description={t.common.emptyDescription}
            actionLabel={t.nav.farms}
            onAction={() => {
              window.location.href = "/farms";
            }}
          />
        )}

        {viewMode === "ready" && (
          <>
            <Card className="border-brand-primary/30 bg-surface">
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <CardTitle>{t.brand.farmerApp}</CardTitle>
                  <SimulatedBadge />
                </div>
                <CardDescription>{t.brand.tagline}</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-3">
                <Link
                  href="/scan"
                  className="inline-flex min-h-[48px] w-full items-center justify-center gap-2 rounded-input bg-brand-primary px-5 text-base font-medium text-brand-primary-fg hover:opacity-90"
                >
                  <Camera className="h-5 w-5" aria-hidden="true" />
                  {t.nav.scan} ({t.crops.maize} · {t.crops.rice} · {t.crops.sorghum})
                </Link>
              </CardContent>
            </Card>

            <div className="grid grid-cols-2 gap-3">
              <MetricCard
                label={t.nav.farms}
                value={SIMULATED_FIELDS.length + localFields.length}
                sublabel={
                  localFields.length > 0
                    ? `Includes ${localFields.length} local draft(s)`
                    : "Fields in demo preview"
                }
                provenance={localFields.length > 0 ? "OBSERVED" : "SIMULATED"}
              />
              <MetricCard
                label="CropVision AI"
                value="NOT_TRAINED"
                sublabel="No fake predictions"
                provenance="OBSERVED"
              />
            </div>

            <Card>
              <CardHeader className="flex-row items-center justify-between space-y-0">
                <div className="flex items-center gap-2">
                  <CloudRain className="h-5 w-5 text-status-info" aria-hidden="true" />
                  <CardTitle>AgroClimate</CardTitle>
                </div>
                <SimulatedBadge />
              </CardHeader>
              <CardContent className="flex flex-col gap-2 text-sm">
                <p className="text-ink-primary">
                  {isEffectivelyOnline
                    ? "Live weather uses Open-Meteo adapter when API URL is configured. Stale cached data is never presented as live."
                    : "Device is offline: cached weather and satellite layers are NOT current."}
                </p>
                {SIMULATED_ALERTS.map((alert) => (
                  <div
                    key={alert.id}
                    className="rounded-input border border-status-warning/40 bg-subtle p-3"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-status-warning">{alert.title}</span>
                      <Badge variant="warning">{alert.severity}</Badge>
                    </div>
                    <p className="mt-1 text-xs text-ink-primary">{alert.message}</p>
                  </div>
                ))}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex-row items-center justify-between space-y-0">
                <CardTitle>Active Fields</CardTitle>
                <Link href="/farms" className="text-sm font-medium text-brand-primary hover:underline">
                  {t.common.viewAll}
                </Link>
              </CardHeader>
              <CardContent className="flex flex-col gap-2">
                {localFields.map((field) => (
                  <div
                    key={field.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-input border border-brand-primary/40 bg-subtle p-3"
                  >
                    <div>
                      <p className="font-medium text-ink-primary">{field.name}</p>
                      <p className="text-xs text-ink-secondary">
                        {t.crops[field.crop]} · {field.stageLabel}
                      </p>
                    </div>
                    <Badge variant="warning">{t.sync.pendingUpload}</Badge>
                  </div>
                ))}
                {SIMULATED_FIELDS.map((field) => (
                  <div
                    key={field.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-input border border-border-subtle p-3"
                  >
                    <div>
                      <p className="font-medium text-ink-primary">{field.name}</p>
                      <p className="text-xs text-ink-secondary">
                        {t.crops[field.crop]} · {field.stageLabel} · {field.areaHa} ha
                      </p>
                    </div>
                    <SimulatedBadge />
                  </div>
                ))}
              </CardContent>
            </Card>
          </>
        )}
      </div>
    </FarmerShell>
  );
}
