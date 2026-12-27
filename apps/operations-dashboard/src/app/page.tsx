"use client";

import React, { useState } from "react";
import Link from "next/link";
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
  NdviTrendChart,
  SeverityBarChart,
  SimulatedBadge
} from "@geobal/ui";
import { OperationsShell } from "@/components/OperationsShell";
import {
  SIMULATED_NDVI_SERIES,
  SIMULATED_OBSERVATIONS,
  SIMULATED_REGISTRY_FIELDS
} from "@/lib/demoData";

export default function OperationsOverviewPage() {
  const { t } = useTranslation();
  const [viewMode, setViewMode] = useState<UiPreviewState>("ready");

  const headerToggle = (
    <div className="flex items-center gap-1" role="group" aria-label="View mode">
      <Button size="sm" variant={viewMode === "ready" ? "primary" : "outline"} aria-pressed={viewMode === "ready"} onClick={() => setViewMode("ready")}>
        Demo
      </Button>
      <Button size="sm" variant={viewMode === "empty" ? "primary" : "outline"} aria-pressed={viewMode === "empty"} onClick={() => setViewMode("empty")}>
        Empty
      </Button>
      <Button size="sm" variant={viewMode === "loading" ? "primary" : "outline"} aria-pressed={viewMode === "loading"} onClick={() => setViewMode("loading")}>
        Loading
      </Button>
      <Button size="sm" variant={viewMode === "error" ? "primary" : "outline"} aria-pressed={viewMode === "error"} onClick={() => setViewMode("error")}>
        Error
      </Button>
    </div>
  );

  return (
    <OperationsShell
      pageTitle={t.nav.overview}
      showSimulatedBanner={viewMode === "ready"}
      headerActions={headerToggle}
    >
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
          message="Operations API (/api/v1/diagnoses) is unreachable or unauthenticated in offline preview mode."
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
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <MetricCard
              label="Registered Fields"
              value={SIMULATED_REGISTRY_FIELDS.length}
              sublabel="Demo cooperative fixtures"
              provenance="SIMULATED"
            />
            <MetricCard
              label="Pending Expert Reviews"
              value={SIMULATED_OBSERVATIONS.length}
              sublabel="Requires agronomist sign-off"
              provenance="SIMULATED"
            />
            <MetricCard
              label="CropVision Status"
              value="NOT_TRAINED"
              sublabel="Honest baseline"
              provenance="OBSERVED"
            />
            <MetricCard
              label="Cloud-Masked Scenes"
              value={SIMULATED_NDVI_SERIES.filter((p) => p.cloudMasked).length}
              sublabel="SCL quality gate (< 70%)"
              provenance="SIMULATED"
            />
          </div>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
            <div className="xl:col-span-2">
              <NdviTrendChart
                title="Mean Field NDVI (Demo Series)"
                subtitle="Sentinel-2 SCL cloud-masked preview — simulated fixture"
                points={SIMULATED_NDVI_SERIES}
                isSimulated
              />
            </div>
            <SeverityBarChart
              title="Observation Triage Severity"
              subtitle="Synthetic preview queue distribution"
              isSimulated
              data={[
                { label: "Low", count: 1, tone: "healthy" },
                { label: "Moderate", count: 1, tone: "warning" },
                { label: "High", count: 1, tone: "danger" }
              ]}
            />
          </div>

          <Card>
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <CardTitle>Recent Surveillance Queue</CardTitle>
              <Link href="/surveillance" className="text-sm font-medium text-brand-primary hover:underline">
                Open Workbench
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
    </OperationsShell>
  );
}
