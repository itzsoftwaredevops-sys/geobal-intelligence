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
  SimulatedBadge,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableHeaderCell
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
  const [layerMode, setLayerMode] = useState<"risk" | "ndvi" | "alerts">("risk");
  const [timeRange, setTimeRange] = useState<"30d" | "90d" | "season">("90d");
  const [viewFormat, setViewFormat] = useState<"map" | "table">("map");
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
              <Select
                label="Active layer"
                value={layerMode}
                onChange={(e) => setLayerMode(e.target.value as "risk" | "ndvi" | "alerts")}
                options={[
                  { value: "risk", label: "Risk clusters (heuristic)" },
                  { value: "ndvi", label: "Mean NDVI (SCL >= 70%)" },
                  { value: "alerts", label: "Active alert count" }
                ]}
              />
              <Select
                label="Time range"
                value={timeRange}
                onChange={(e) => setTimeRange(e.target.value as "30d" | "90d" | "season")}
                options={[
                  { value: "30d", label: "Last 30 days (fixture)" },
                  { value: "90d", label: "Last 90 days (fixture)" },
                  { value: "season", label: "Current season (fixture)" }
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
            <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 space-y-0">
              <div>
                <CardTitle>Regional Risk Grid ({layerMode.toUpperCase()} · {timeRange})</CardTitle>
                <CardDescription>Coarsened k ≥ 10 cells — select a cell or switch to accessible table view</CardDescription>
              </div>
              <div className="flex items-center gap-2">
                <div className="inline-flex rounded-input border border-border-subtle p-0.5" role="group" aria-label="Grid view format">
                  <Button size="sm" variant={viewFormat === "map" ? "primary" : "ghost"} aria-pressed={viewFormat === "map"} onClick={() => setViewFormat("map")}>
                    Map
                  </Button>
                  <Button size="sm" variant={viewFormat === "table" ? "primary" : "ghost"} aria-pressed={viewFormat === "table"} onClick={() => setViewFormat("table")}>
                    Table
                  </Button>
                </div>
                <SimulatedBadge />
              </div>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              {provenanceFilter !== "SIMULATED" ? (
                <div className="flex min-h-[280px] flex-col items-center justify-center rounded-card border border-dashed border-border-subtle bg-subtle p-6 text-center">
                  <p className="font-display text-base font-semibold text-ink-primary">
                    No {provenanceFilter} data ingested yet
                  </p>
                  <p className="mt-1 max-w-sm text-sm text-ink-secondary">
                    Real regional indicators remain empty (distinct from zero) until authorized data pipelines and approved farm cohorts are activated.
                  </p>
                </div>
              ) : viewFormat === "table" ? (
                <TableContainer>
                  <TableHead>
                    <tr>
                      <TableHeaderCell>Cell</TableHeaderCell>
                      <TableHeaderCell>Crop</TableHeaderCell>
                      <TableHeaderCell>Farms (k ≥ 10)</TableHeaderCell>
                      <TableHeaderCell>Risk</TableHeaderCell>
                      <TableHeaderCell>Mean NDVI</TableHeaderCell>
                      <TableHeaderCell>Alerts</TableHeaderCell>
                      <TableHeaderCell>Provenance</TableHeaderCell>
                    </tr>
                  </TableHead>
                  <TableBody>
                    {visibleCells.map((cell) => (
                      <tr key={cell.id}>
                        <TableCell className="font-medium">{cell.regionName}</TableCell>
                        <TableCell>{t.crops[cell.primaryCrop]}</TableCell>
                        <TableCell className="tabular-nums">{cell.farmClusterCount}</TableCell>
                        <TableCell>{cell.riskLevel}</TableCell>
                        <TableCell className="tabular-nums">{cell.meanNdvi?.toFixed(2) ?? "Suppressed"}</TableCell>
                        <TableCell className="tabular-nums">{cell.activeAlerts}</TableCell>
                        <TableCell><SimulatedBadge /></TableCell>
                      </tr>
                    ))}
                  </TableBody>
                </TableContainer>
              ) : (
                <>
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
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-input border border-border-subtle bg-subtle px-3 py-2 text-xs text-ink-secondary">
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="inline-flex items-center gap-1.5">
                      <span aria-hidden="true" className="inline-block h-2.5 w-2.5 rounded-full bg-status-healthy" />
                      Low risk
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <span aria-hidden="true" className="inline-block h-2.5 w-2.5 rounded-sm bg-status-warning" />
                      Moderate risk
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <span aria-hidden="true" className="inline-block h-2.5 w-2.5 rotate-45 bg-status-danger" />
                      High risk
                    </span>
                  </div>
                  <span>Illustrative coarse grid · Suppressed if k &lt; 10 · No private coordinates</span>
                </div>
                </>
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
