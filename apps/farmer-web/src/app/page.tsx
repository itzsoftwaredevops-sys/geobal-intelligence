"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Camera, ChevronDown, ChevronUp, CloudRain, Sprout } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import type { UiPreviewState } from "@geobal/shared-types";
import {
  Badge,
  Button,
  Card,
  CardContent,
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
  const [demoControlsOpen, setDemoControlsOpen] = useState(false);

  const isDemo = viewMode === "ready";
  const pendingCount = mutations.filter(
    (m) => m.state === "PENDING" || m.state === "FAILED" || m.state === "CONFLICT"
  ).length;

  return (
    <FarmerShell pageTitle={t.nav.home} showSimulatedBanner={isDemo}>
      <div className="flex flex-col gap-4">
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
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-12 lg:items-start lg:gap-6">
            <div className="flex flex-col gap-4 lg:col-span-7">
            <div className="rounded-card border border-[#10382F]/20 bg-[#051916] p-5 text-[#F1F4EC] lg:p-6">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#B4E9C4]">
                  {t.brand.farmerApp}
                </span>
                <SimulatedBadge />
              </div>
              <p className="mt-2 font-editorial text-2xl leading-tight tracking-[-0.02em] sm:text-3xl">
                {t.brand.tagline}
              </p>
              <div className="mt-4 flex flex-col gap-2 sm:flex-row">
                <Link
                  href="/scan"
                  className="inline-flex min-h-[48px] flex-1 items-center justify-center gap-2 rounded-full bg-[#B4E9C4] px-5 text-sm font-semibold text-[#051916] hover:bg-[#E8F7E9]"
                >
                  <Camera className="h-4 w-4" aria-hidden="true" />
                  {t.nav.scan} ({t.crops.maize} · {t.crops.rice} · {t.crops.sorghum})
                </Link>
                <Link
                  href="/discover"
                  className="inline-flex min-h-[48px] items-center justify-center rounded-full border border-[#CFEADB]/35 px-4 text-sm font-medium text-[#F1F4EC] hover:border-[#B4E9C4] hover:text-[#B4E9C4]"
                >
                  Overview &amp; demo
                </Link>
              </div>
              <div className="mt-4 grid grid-cols-3 gap-2 border-t border-[#CFEADB]/15 pt-3 text-center text-xs text-[#C8DED3]">
                <Link href="/farms" className="rounded-input py-1.5 hover:bg-white/5 hover:text-[#B4E9C4]">
                  <span className="block font-semibold text-[#F1F4EC] tabular-nums">{SIMULATED_FIELDS.length + localFields.length}</span>
                  <span>{t.nav.farms}</span>
                </Link>
                <Link href="/more" className="rounded-input py-1.5 hover:bg-white/5 hover:text-[#B4E9C4]">
                  <span className="block font-semibold text-[#F1F4EC] tabular-nums">{pendingCount}</span>
                  <span>Queued</span>
                </Link>
                <Link href="/advisor" className="rounded-input py-1.5 hover:bg-white/5 hover:text-[#B4E9C4]">
                  <span className="block font-semibold text-[#F1F4EC]">5</span>
                  <span>Offline locales</span>
                </Link>
              </div>
            </div>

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
            </div>

            <div className="flex flex-col gap-4 lg:col-span-5">
            <div className="grid grid-cols-1 gap-3 min-[520px]:grid-cols-2 lg:grid-cols-1">
              <MetricCard
                label={t.nav.farms}
                value={SIMULATED_FIELDS.length + localFields.length}
                sublabel={
                  localFields.length > 0
                    ? `Includes ${localFields.length} local draft(s)`
                    : "Fields in sample preview"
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
                    ? "Live weather feeds are currently inactive. Sample forecast shown below; stale cached weather is never shown as live."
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
            </div>
          </div>
        )}

        {/* Collapsible Demo Controls Disclosure (collapsed by default) */}
        <div className="rounded-card border border-border-subtle bg-surface">
          <button
            type="button"
            aria-expanded={demoControlsOpen}
            aria-controls="farmer-demo-controls"
            onClick={() => setDemoControlsOpen((prev) => !prev)}
            className="flex min-h-[44px] w-full items-center justify-between gap-2 px-4 py-2.5 text-left text-xs font-semibold text-ink-secondary hover:text-ink-primary"
          >
            <span>{t.preview.demoControls}</span>
            {demoControlsOpen ? (
              <ChevronUp className="h-4 w-4 shrink-0" aria-hidden="true" />
            ) : (
              <ChevronDown className="h-4 w-4 shrink-0" aria-hidden="true" />
            )}
          </button>
          {demoControlsOpen && (
            <div
              id="farmer-demo-controls"
              className="flex flex-wrap items-center gap-2 border-t border-border-subtle p-3 text-xs"
            >
              <Button
                size="sm"
                variant={viewMode === "ready" ? "primary" : "outline"}
                aria-pressed={viewMode === "ready"}
                onClick={() => setViewMode("ready")}
              >
                {t.preview.demoMode}
              </Button>
              <Button
                size="sm"
                variant={viewMode === "empty" ? "primary" : "outline"}
                aria-pressed={viewMode === "empty"}
                onClick={() => setViewMode("empty")}
              >
                {t.preview.baselineEmpty}
              </Button>
              <Button
                size="sm"
                variant={viewMode === "loading" ? "primary" : "outline"}
                aria-pressed={viewMode === "loading"}
                onClick={() => setViewMode("loading")}
              >
                {t.preview.loadingState}
              </Button>
              <Button
                size="sm"
                variant={viewMode === "error" ? "primary" : "outline"}
                aria-pressed={viewMode === "error"}
                onClick={() => setViewMode("error")}
              >
                {t.preview.errorState}
              </Button>
              <Button
                size="sm"
                variant={simulatedOffline ? "secondary" : "outline"}
                aria-pressed={simulatedOffline}
                onClick={toggleSimulatedOffline}
              >
                {t.preview.offlineToggle}
              </Button>
            </div>
          )}
        </div>
      </div>
    </FarmerShell>
  );
}
