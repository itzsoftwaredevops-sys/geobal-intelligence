"use client";

import React, { useState } from "react";
import { Globe2, Lock, ShieldAlert } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import type { NdviPoint, RegionalRiskCell } from "@geobal/shared-types";
import {
  AppShell,
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  MetricCard,
  NdviTrendChart,
  Select,
  SimulatedBadge
} from "@geobal/ui";

const SIMULATED_CELLS: RegionalRiskCell[] = [
  {
    id: "cell-ng-nw",
    regionName: "Northwest Savannah (Demo Cell)",
    countryCode: "NG",
    farmClusterCount: 48,
    kAnonymityThreshold: 10,
    primaryCrop: "sorghum",
    riskLevel: "moderate",
    meanNdvi: 0.52,
    activeAlerts: 2,
    provenance: "SIMULATED",
    svgX: 165,
    svgY: 110,
    isSimulated: true
  },
  {
    id: "cell-ng-nc",
    regionName: "North Central Belt (Demo Cell)",
    countryCode: "NG",
    farmClusterCount: 64,
    kAnonymityThreshold: 10,
    primaryCrop: "maize",
    riskLevel: "low",
    meanNdvi: 0.67,
    activeAlerts: 0,
    provenance: "SIMULATED",
    svgX: 255,
    svgY: 165,
    isSimulated: true
  },
  {
    id: "cell-ng-river",
    regionName: "Fadama Lowland Basin (Demo Cell)",
    countryCode: "NG",
    farmClusterCount: 31,
    kAnonymityThreshold: 10,
    primaryCrop: "rice",
    riskLevel: "high",
    meanNdvi: 0.44,
    activeAlerts: 3,
    provenance: "SIMULATED",
    svgX: 195,
    svgY: 225,
    isSimulated: true
  }
];

const SIMULATED_REGION_NDVI: NdviPoint[] = [
  { date: "2026-10-05", ndvi: 0.49, cloudMasked: false, validPixelPct: 89 },
  { date: "2026-10-20", ndvi: 0.56, cloudMasked: false, validPixelPct: 84 },
  { date: "2026-11-04", ndvi: null, cloudMasked: true, validPixelPct: 41 },
  { date: "2026-11-19", ndvi: 0.54, cloudMasked: false, validPixelPct: 82 },
  { date: "2026-12-04", ndvi: 0.52, cloudMasked: false, validPixelPct: 90 }
];

export default function CommandConsolePage() {
  const { t } = useTranslation();
  const [selectedCrop, setSelectedCrop] = useState("all");
  const [provenanceFilter, setProvenanceFilter] = useState("SIMULATED");
  const [activeCellId, setActiveCellId] = useState(SIMULATED_CELLS[0]?.id ?? "");

  const visibleCells = SIMULATED_CELLS.filter((cell) =>
    selectedCrop === "all" ? true : cell.primaryCrop === selectedCrop
  );
  const activeCell =
    visibleCells.find((c) => c.id === activeCellId) ?? visibleCells[0] ?? null;

  return (
    <AppShell
      appName={t.brand.commandApp}
      pageTitle={t.nav.commandConsole}
      scopeLabel="Privacy Gate: k ≥ 10 distinct farms per spatial cell"
      showSimulatedBanner
      navItems={[
        {
          href: "/",
          label: t.nav.commandConsole,
          icon: <Globe2 className="h-4 w-4" />,
          active: true
        }
      ]}
      headerActions={
        <Badge variant="info">
          <Lock className="h-3 w-3" aria-hidden="true" />
          k ≥ 10 farms
        </Badge>
      }
    >
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        {/* Left Filter Rail */}
        <aside className="flex flex-col gap-4 xl:col-span-3">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Geographic &amp; Data Filters</CardTitle>
              <CardDescription>
                Macro console exposes only anonymized, aggregated cells.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-4">
              <Select
                label="Crop focus"
                value={selectedCrop}
                onChange={(e) => setSelectedCrop(e.target.value)}
                options={[
                  { value: "all", label: "All crops" },
                  { value: "maize", label: t.crops.maize },
                  { value: "rice", label: t.crops.rice },
                  { value: "sorghum", label: t.crops.sorghum }
                ]}
              />
              <Select
                label="Data provenance class"
                value={provenanceFilter}
                onChange={(e) => setProvenanceFilter(e.target.value)}
                options={[
                  { value: "SIMULATED", label: "SIMULATED (preview fixture)" },
                  { value: "OBSERVED", label: "OBSERVED (0 live records)" },
                  { value: "MODEL_ESTIMATE", label: "MODEL_ESTIMATE (0 live records)" },
                  { value: "FORECAST", label: "FORECAST (0 live records)" }
                ]}
              />
              <Button variant="outline" size="sm" disabled>
                Authorized Export (data_access_grants)
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="flex items-start gap-2.5 p-4 text-xs text-ink-secondary">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-status-warning" aria-hidden="true" />
              <p>
                Live vector-tile layers and PostGIS aggregates are inactive pending external map-provider licensing and authorized cohort activation. No real-world national statistics are displayed here.
              </p>
            </CardContent>
          </Card>
        </aside>

        {/* Central Spatial Aggregation Canvas */}
        <section className="flex flex-col gap-4 xl:col-span-5" aria-label="Regional risk grid">
          <Card className="h-full">
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle>Regional Risk Grid (MapLibre Shell)</CardTitle>
                <CardDescription>Select a coarsened cell to inspect indicators</CardDescription>
              </div>
              <SimulatedBadge />
            </CardHeader>
            <CardContent>
              {provenanceFilter !== "SIMULATED" ? (
                <div className="flex min-h-[280px] flex-col items-center justify-center rounded-card border border-dashed border-border-subtle bg-subtle p-6 text-center">
                  <p className="font-display text-base font-semibold text-ink-primary">
                    No {provenanceFilter} data ingested yet
                  </p>
                  <p className="mt-1 max-w-sm text-sm text-ink-secondary">
                    Real regional indicators remain empty until authorized data pipelines and approved farm cohorts are activated.
                  </p>
                </div>
              ) : (
                <div className="overflow-hidden rounded-card border border-border-subtle bg-canvas p-3">
                  <svg
                    viewBox="0 0 420 310"
                    role="img"
                    aria-label="Simulated aggregated regional agricultural grid"
                    className="h-auto w-full"
                  >
                    {/* Abstract background graticule */}
                    {[60, 120, 180, 240].map((y) => (
                      <line
                        key={`h-${y}`}
                        x1="0"
                        y1={y}
                        x2="420"
                        y2={y}
                        stroke="var(--border-subtle)"
                        strokeDasharray="4 4"
                      />
                    ))}
                    {[84, 168, 252, 336].map((x) => (
                      <line
                        key={`v-${x}`}
                        x1={x}
                        y1="0"
                        x2={x}
                        y2="310"
                        stroke="var(--border-subtle)"
                        strokeDasharray="4 4"
                      />
                    ))}
                    {/* Abstract regional perimeter */}
                    <path
                      d="M70 85 L180 45 L335 75 L360 190 L285 270 L145 265 L65 180 Z"
                      fill="var(--bg-subtle)"
                      stroke="var(--border-subtle)"
                      strokeWidth="2"
                    />
                    {visibleCells.map((cell) => {
                      const isActive = cell.id === activeCell?.id;
                      const fill =
                        cell.riskLevel === "high"
                          ? "var(--status-danger)"
                          : cell.riskLevel === "moderate"
                            ? "var(--status-warning)"
                            : "var(--status-healthy)";
                      return (
                        <g
                          key={cell.id}
                          role="button"
                          tabIndex={0}
                          aria-label={`${cell.regionName}, ${cell.riskLevel} risk`}
                          onClick={() => setActiveCellId(cell.id)}
                          onKeyDown={(e) => {
                            if (e.key === "Enter" || e.key === " ") {
                              e.preventDefault();
                              setActiveCellId(cell.id);
                            }
                          }}
                          className="cursor-pointer focus:outline-none"
                        >
                          <circle
                            cx={cell.svgX}
                            cy={cell.svgY}
                            r={isActive ? 34 : 26}
                            fill={fill}
                            fillOpacity={isActive ? 0.42 : 0.25}
                            stroke={fill}
                            strokeWidth={isActive ? 3 : 1.5}
                          />
                          <circle cx={cell.svgX} cy={cell.svgY} r="5" fill={fill} />
                          <text
                            x={cell.svgX}
                            y={cell.svgY + (isActive ? 48 : 40)}
                            textAnchor="middle"
                            fontSize="11"
                            fontWeight="600"
                            fill="var(--text-primary)"
                          >
                            {t.crops[cell.primaryCrop]} (n={cell.farmClusterCount})
                          </text>
                        </g>
                      );
                    })}
                  </svg>
                </div>
              )}
            </CardContent>
          </Card>
        </section>

        {/* Right Contextual Drawer */}
        <section className="flex flex-col gap-4 xl:col-span-4" aria-label="Selected cell analytics">
          {activeCell && provenanceFilter === "SIMULATED" ? (
            <>
              <div className="grid grid-cols-2 gap-3">
                <MetricCard
                  label="Farms in Cell (k ≥ 10)"
                  value={activeCell.farmClusterCount}
                  provenance="SIMULATED"
                />
                <MetricCard
                  label="Active Alerts"
                  value={activeCell.activeAlerts}
                  provenance="SIMULATED"
                />
              </div>
              <Card>
                <CardHeader>
                  <div className="flex items-center justify-between gap-2">
                    <CardTitle className="text-base">{activeCell.regionName}</CardTitle>
                    <Badge
                      variant={
                        activeCell.riskLevel === "high"
                          ? "danger"
                          : activeCell.riskLevel === "moderate"
                            ? "warning"
                            : "healthy"
                      }
                    >
                      {activeCell.riskLevel}
                    </Badge>
                  </div>
                  <CardDescription>
                    Primary crop: {t.crops[activeCell.primaryCrop]} · Mean NDVI:{" "}
                    {activeCell.meanNdvi?.toFixed(2) ?? "—"}
                  </CardDescription>
                </CardHeader>
              </Card>
              <NdviTrendChart
                title="Cell Vegetation Index (Demo)"
                points={SIMULATED_REGION_NDVI}
                isSimulated
              />
            </>
          ) : null}
        </section>
      </div>
    </AppShell>
  );
}
