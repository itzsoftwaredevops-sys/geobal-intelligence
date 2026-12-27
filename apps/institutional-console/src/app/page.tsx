"use client";

import React, { useMemo, useState } from "react";
import { Filter, Globe2, Lock, ShieldAlert } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import type { ProvenanceClass } from "@geobal/shared-types";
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
import {
  COMMAND_LAYERS,
  COMMAND_WINDOWS,
  deriveCommandView,
  formatNdviDisplay,
  getNdviShortBadge,
  type CommandLayer,
  type CommandWindowId,
  type DerivedCommandCell
} from "./commandData";

function riskColor(risk: DerivedCommandCell["riskLevel"]): string {
  if (risk === "high") return "var(--status-danger)";
  if (risk === "moderate") return "var(--status-warning)";
  return "var(--status-healthy)";
}

function ndviColor(cell: DerivedCommandCell): string {
  if (cell.ndviStatus === "CLOUD_EXCLUDED") return "var(--status-warning)";
  if (cell.ndviStatus === "MISSING" || cell.meanNdvi === null) return "var(--text-secondary)";
  if (cell.meanNdvi >= 0.62) return "var(--status-healthy)";
  if (cell.meanNdvi >= 0.5) return "var(--brand-accent)";
  return "var(--status-warning)";
}

function alertColor(count: number | null): string {
  if (count === null) return "var(--text-secondary)";
  if (count >= 3) return "var(--status-danger)";
  if (count >= 1) return "var(--status-warning)";
  return "var(--status-healthy)";
}

function buildCellAriaLabel(
  cell: DerivedCommandCell,
  layer: CommandLayer,
  cropLabel: string
): string {
  if (cell.suppressed) {
    return `${cell.regionName}, ${cropLabel}, Suppressed (k < 10)`;
  }
  if (layer === "ndvi") {
    return `${cell.regionName}, ${cropLabel}, Mean NDVI ${formatNdviDisplay(cell)}, ${cell.farmClusterCount} farms`;
  }
  if (layer === "alerts") {
    const count = cell.activeAlerts ?? 0;
    return `${cell.regionName}, ${cropLabel}, ${count} active ${count === 1 ? "alert" : "alerts"}, ${cell.farmClusterCount} farms`;
  }
  return `${cell.regionName}, ${cropLabel}, ${cell.riskLevel} risk, ${cell.farmClusterCount} farms`;
}

function renderDiamondPoints(cx: number, cy: number, r: number): string {
  return `${cx},${cy - r} ${cx + r},${cy} ${cx},${cy + r} ${cx - r},${cy}`;
}

interface Box {
  left: number;
  right: number;
  top: number;
  bottom: number;
}

function boxesOverlap(a: Box, b: Box, pad = 2): boolean {
  return (
    a.left < b.right + pad &&
    a.right + pad > b.left &&
    a.top < b.bottom + pad &&
    a.bottom + pad > b.top
  );
}

function getMarkerRadius(cell: DerivedCommandCell, layer: CommandLayer, isActive: boolean): number {
  if (cell.suppressed) return isActive ? 30 : 25;
  if (layer === "alerts") return 22 + Math.min(14, (cell.activeAlerts ?? 0) * 3.5) + (isActive ? 3 : 0);
  if (layer === "ndvi") return isActive ? 33 : 28;
  if (cell.riskLevel === "high") return isActive ? 34 : 28;
  if (cell.riskLevel === "moderate") return isActive ? 28 : 23;
  return isActive ? 32 : 26;
}

interface LabelPlacement {
  x: number;
  y: number;
  anchor: "middle" | "start" | "end";
  text: string;
  box: Box;
}

function computeLabelPlacements(
  cells: DerivedCommandCell[],
  layer: CommandLayer,
  activeCellId: string | undefined,
  cropNames: Record<string, string>
): Map<string, LabelPlacement> {
  const markerBoxes: Array<{ id: string; box: Box; r: number }> = cells.map((cell) => {
    const r = getMarkerRadius(cell, layer, cell.id === activeCellId);
    return {
      id: cell.id,
      r,
      box: { left: cell.svgX - r, right: cell.svgX + r, top: cell.svgY - r, bottom: cell.svgY + r }
    };
  });
  const placedLabels: Box[] = [];
  const result = new Map<string, LabelPlacement>();

  // Deterministic order: place largest markers' labels first so crowded neighbors yield cleanly.
  const ordered = [...cells].sort((a, b) => {
    const ra = getMarkerRadius(a, layer, a.id === activeCellId);
    const rb = getMarkerRadius(b, layer, b.id === activeCellId);
    return rb - ra || a.id.localeCompare(b.id);
  });

  for (const cell of ordered) {
    const text = `${cropNames[cell.primaryCrop] ?? cell.primaryCrop}${cell.suppressed ? " (k<10)" : ` (n=${cell.farmClusterCount})`}`;
    const r = getMarkerRadius(cell, layer, cell.id === activeCellId);
    const w = Math.max(70, text.length * 7.6 + 8);
    const h = 18;
    const gap = 7;

    const candidates: Array<{ x: number; y: number; anchor: "middle" | "start" | "end"; box: Box }> = [
      // Below
      { x: cell.svgX, y: cell.svgY + r + gap + 12, anchor: "middle", box: { left: cell.svgX - w / 2, right: cell.svgX + w / 2, top: cell.svgY + r + gap, bottom: cell.svgY + r + gap + h } },
      // Above
      { x: cell.svgX, y: cell.svgY - r - gap, anchor: "middle", box: { left: cell.svgX - w / 2, right: cell.svgX + w / 2, top: cell.svgY - r - gap - h + 3, bottom: cell.svgY - r - gap + 3 } },
      // Right
      { x: cell.svgX + r + gap, y: cell.svgY + 5, anchor: "start", box: { left: cell.svgX + r + gap, right: cell.svgX + r + gap + w, top: cell.svgY - h / 2 + 2, bottom: cell.svgY + h / 2 + 2 } },
      // Left
      { x: cell.svgX - r - gap, y: cell.svgY + 5, anchor: "end", box: { left: cell.svgX - r - gap - w, right: cell.svgX - r - gap, top: cell.svgY - h / 2 + 2, bottom: cell.svgY + h / 2 + 2 } },
      // Bottom-right
      { x: cell.svgX + r * 0.6, y: cell.svgY + r + gap + 12, anchor: "start", box: { left: cell.svgX + r * 0.6, right: cell.svgX + r * 0.6 + w, top: cell.svgY + r + gap, bottom: cell.svgY + r + gap + h } },
      // Top-left
      { x: cell.svgX - r * 0.6, y: cell.svgY - r - gap, anchor: "end", box: { left: cell.svgX - r * 0.6 - w, right: cell.svgX - r * 0.6, top: cell.svgY - r - gap - h + 3, bottom: cell.svgY - r - gap + 3 } },
      // Bottom-left
      { x: cell.svgX - r * 0.4, y: cell.svgY + r + gap + 12, anchor: "end", box: { left: cell.svgX - r * 0.4 - w, right: cell.svgX - r * 0.4, top: cell.svgY + r + gap, bottom: cell.svgY + r + gap + h } },
      // Top-right
      { x: cell.svgX + r * 0.4, y: cell.svgY - r - gap, anchor: "start", box: { left: cell.svgX + r * 0.4, right: cell.svgX + r * 0.4 + w, top: cell.svgY - r - gap - h + 3, bottom: cell.svgY - r - gap + 3 } },
      // Shifted offsets (+-24px) for tight seasonal alert clusters
      { x: cell.svgX + 24, y: cell.svgY + r + gap + 12, anchor: "middle", box: { left: cell.svgX + 24 - w / 2, right: cell.svgX + 24 + w / 2, top: cell.svgY + r + gap, bottom: cell.svgY + r + gap + h } },
      { x: cell.svgX - 24, y: cell.svgY + r + gap + 12, anchor: "middle", box: { left: cell.svgX - 24 - w / 2, right: cell.svgX - 24 + w / 2, top: cell.svgY + r + gap, bottom: cell.svgY + r + gap + h } },
      { x: cell.svgX + 24, y: cell.svgY - r - gap, anchor: "middle", box: { left: cell.svgX + 24 - w / 2, right: cell.svgX + 24 + w / 2, top: cell.svgY - r - gap - h + 3, bottom: cell.svgY - r - gap + 3 } },
      { x: cell.svgX - 24, y: cell.svgY - r - gap, anchor: "middle", box: { left: cell.svgX - 24 - w / 2, right: cell.svgX - 24 + w / 2, top: cell.svgY - r - gap - h + 3, bottom: cell.svgY - r - gap + 3 } }
    ];

    const chosen =
      candidates.find(
        (c) =>
          c.box.left >= 4 &&
          c.box.right <= 416 &&
          c.box.top >= 10 &&
          c.box.bottom <= 304 &&
          !markerBoxes.some((mb) => boxesOverlap(c.box, mb.box, 3)) &&
          !placedLabels.some((lb) => boxesOverlap(c.box, lb, 3))
      ) ?? candidates[0]!;

    placedLabels.push(chosen.box);
    result.set(cell.id, { ...chosen, text });
  }
  return result;
}

export default function CommandConsolePage() {
  const { t } = useTranslation();
  const [selectedCrop, setSelectedCrop] = useState("all");
  const [provenanceFilter, setProvenanceFilter] = useState<ProvenanceClass>("SIMULATED");
  const [layerMode, setLayerMode] = useState<CommandLayer>("risk");
  const [timeRange, setTimeRange] = useState<CommandWindowId>("90d");
  const [viewFormat, setViewFormat] = useState<"map" | "table">("map");
  const [activeCellId, setActiveCellId] = useState("cell-ng-nw");
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);
  const [focusedCellId, setFocusedCellId] = useState<string | null>(null);

  const derived = useMemo(
    () =>
      deriveCommandView({
        crop: selectedCrop,
        provenance: provenanceFilter,
        layer: layerMode,
        timeWindow: timeRange,
        activeCellId
      }),
    [selectedCrop, provenanceFilter, layerMode, timeRange, activeCellId]
  );

  const activeCell = derived.activeCell;
  const layerMeta = COMMAND_LAYERS[layerMode];
  const isTable = viewFormat === "table";

  const labelPlacements = useMemo(
    () =>
      computeLabelPlacements(derived.cells, layerMode, activeCell?.id, {
        maize: t.crops.maize,
        rice: t.crops.rice,
        sorghum: t.crops.sorghum
      }),
    [derived.cells, layerMode, activeCell?.id, t.crops.maize, t.crops.rice, t.crops.sorghum]
  );

  const cropSummary =
    selectedCrop === "all"
      ? "All crops"
      : t.crops[selectedCrop as keyof typeof t.crops] ?? selectedCrop;

  return (
    <AppShell
      appName={t.brand.commandApp}
      pageTitle={t.nav.commandConsole}
      scopeLabel="Privacy Gate: k ≥ 10 distinct farms per spatial cell"
      showSimulatedBanner={!derived.unavailable}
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
      <div className="flex flex-col gap-4">
        {/* Compact mobile filter summary bar so map/table renders above the fold at 390px */}
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-card border border-border-subtle bg-surface px-3.5 py-2.5 text-xs xl:hidden">
          <div className="flex min-w-0 flex-wrap items-center gap-1.5 text-ink-secondary">
            <span className="font-semibold text-ink-primary">{layerMeta.shortLabel}</span>
            <span aria-hidden="true">·</span>
            <span>{derived.window.shortLabel}</span>
            <span aria-hidden="true">·</span>
            <span>{cropSummary}</span>
            <span aria-hidden="true">·</span>
            <span>{provenanceFilter}</span>
          </div>
          <Button
            size="sm"
            variant="outline"
            aria-expanded={mobileFiltersOpen}
            aria-controls="command-filter-rail"
            onClick={() => setMobileFiltersOpen((prev) => !prev)}
          >
            <Filter className="h-3.5 w-3.5" aria-hidden="true" />
            {mobileFiltersOpen ? "Hide filters" : "Filters"}
          </Button>
        </div>

        <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
          {/* Left Filter Rail */}
          <aside
            id="command-filter-rail"
            className={`${mobileFiltersOpen ? "flex" : "hidden"} flex-col gap-4 xl:col-span-3 xl:flex`}
          >
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-base">Geographic &amp; Data Filters</CardTitle>
                <CardDescription>
                  Aggregated, privacy-suppressed cells only. No individual farm locations.
                </CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-3.5">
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
                  onChange={(e) => setProvenanceFilter(e.target.value as ProvenanceClass)}
                  options={[
                    { value: "SIMULATED", label: "Sample data" },
                    { value: "OBSERVED", label: "Observed (0 live)" },
                    { value: "MODEL_ESTIMATE", label: "Model estimate (0)" },
                    { value: "FORECAST", label: "Forecast (0)" }
                  ]}
                />
                <Select
                  label="Active layer"
                  value={layerMode}
                  onChange={(e) => setLayerMode(e.target.value as CommandLayer)}
                  options={[
                    { value: "risk", label: COMMAND_LAYERS.risk.optionLabel },
                    { value: "ndvi", label: COMMAND_LAYERS.ndvi.optionLabel },
                    { value: "alerts", label: COMMAND_LAYERS.alerts.optionLabel }
                  ]}
                />
                <Select
                  label="Time range"
                  value={timeRange}
                  onChange={(e) => setTimeRange(e.target.value as CommandWindowId)}
                  options={[
                    { value: "30d", label: COMMAND_WINDOWS["30d"].optionLabel },
                    { value: "90d", label: COMMAND_WINDOWS["90d"].optionLabel },
                    { value: "season", label: COMMAND_WINDOWS.season.optionLabel }
                  ]}
                />
                <div className="rounded-input border border-border-subtle bg-subtle px-3 py-2 text-[11px] leading-relaxed text-ink-secondary">
                  <p className="font-semibold text-ink-primary">Active selection</p>
                  <p className="mt-0.5 break-words">{derived.window.label}</p>
                  <p className="break-words">Units: {layerMeta.unitLabel} · Clear pixels ≥ 70% · k ≥ 10 farms</p>
                </div>
                <div className="flex flex-col gap-1.5 pt-1">
                  <Button variant="outline" size="sm" disabled>
                    Export Regional Summary (Approval required)
                  </Button>
                  <p className="text-[11px] leading-snug text-ink-secondary">
                    Exports require approved institutional access and active data pipelines.
                  </p>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="flex items-start gap-2.5 p-4 text-xs text-ink-secondary">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-status-warning" aria-hidden="true" />
                <p>
                  Live vector-tile layers and satellite feeds are inactive pending licensing and cohort activation. Synthetic preview dates are fixed for reproducibility.
                </p>
              </CardContent>
            </Card>
          </aside>

          {/* Central Spatial Aggregation Canvas */}
          <section
            className={`flex flex-col gap-4 ${isTable ? "xl:col-span-6" : "xl:col-span-5"}`}
            aria-label="Regional risk grid"
          >
            <Card className="h-full">
              <CardHeader className="flex-row flex-wrap items-start justify-between gap-3 space-y-0">
                <div className="min-w-0">
                  <CardTitle className="text-base sm:text-lg">
                    Regional Grid · {layerMeta.shortLabel}
                  </CardTitle>
                  <CardDescription className="mt-0.5 break-words">
                    {derived.window.label} · Units: {layerMeta.unitLabel}
                  </CardDescription>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <div
                    className="inline-flex rounded-input border border-border-subtle p-0.5"
                    role="group"
                    aria-label="Grid view format"
                  >
                    <Button
                      size="sm"
                      variant={viewFormat === "map" ? "primary" : "ghost"}
                      aria-pressed={viewFormat === "map"}
                      onClick={() => setViewFormat("map")}
                    >
                      Map
                    </Button>
                    <Button
                      size="sm"
                      variant={viewFormat === "table" ? "primary" : "ghost"}
                      aria-pressed={viewFormat === "table"}
                      onClick={() => setViewFormat("table")}
                    >
                      Table
                    </Button>
                  </div>
                  {!derived.unavailable && <SimulatedBadge />}
                </div>
              </CardHeader>

              <CardContent className="flex flex-col gap-3">
                {derived.unavailable ? (
                  <div className="flex min-h-[280px] flex-col items-center justify-center rounded-card border border-dashed border-border-subtle bg-subtle p-6 text-center">
                    <p className="font-display text-base font-semibold text-ink-primary">
                      No {derived.provenance} data ingested yet
                    </p>
                    <p className="mt-1.5 max-w-sm text-sm text-ink-secondary">
                      Real regional indicators stay unavailable (distinct from zero) until authorized pipelines and approved farm cohorts are activated.
                    </p>
                  </div>
                ) : isTable ? (
                  <TableContainer ariaLabel="Aggregated regional cells table">
                    <TableHead>
                      <tr>
                        <TableHeaderCell className="px-2.5 py-2.5 text-[11px]">Cell</TableHeaderCell>
                        <TableHeaderCell className="px-2.5 py-2.5 text-[11px]">Crop</TableHeaderCell>
                        <TableHeaderCell className="px-2.5 py-2.5 text-[11px]">Farms</TableHeaderCell>
                        <TableHeaderCell className={`px-2.5 py-2.5 text-[11px] ${layerMode === "risk" ? "bg-subtle text-brand-primary" : ""}`}>
                          Risk
                        </TableHeaderCell>
                        <TableHeaderCell className={`px-2.5 py-2.5 text-[11px] ${layerMode === "ndvi" ? "bg-subtle text-brand-primary" : ""}`}>
                          Mean NDVI
                        </TableHeaderCell>
                        <TableHeaderCell className={`px-2.5 py-2.5 text-[11px] ${layerMode === "alerts" ? "bg-subtle text-brand-primary" : ""}`}>
                          Alerts
                        </TableHeaderCell>
                      </tr>
                    </TableHead>
                    <TableBody>
                      {derived.cells.map((cell) => {
                        const isActive = cell.id === activeCell?.id;
                        return (
                          <tr
                            key={cell.id}
                            className={isActive ? "bg-subtle/70" : undefined}
                          >
                            <TableCell className="px-2.5 py-2.5 text-xs font-medium">
                              <button
                                type="button"
                                aria-pressed={isActive}
                                onClick={() => setActiveCellId(cell.id)}
                                className={`text-left text-xs leading-snug hover:text-brand-primary focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-primary ${
                                  isActive ? "font-semibold text-brand-primary" : "text-ink-primary"
                                }`}
                              >
                                {cell.regionName}
                              </button>
                            </TableCell>
                            <TableCell className="px-2.5 py-2.5 text-xs">{t.crops[cell.primaryCrop]}</TableCell>
                            <TableCell className="px-2.5 py-2.5 text-xs tabular-nums">
                              {cell.suppressed ? "Suppressed (k < 10)" : cell.farmClusterCount}
                            </TableCell>
                            <TableCell className={`px-2.5 py-2.5 text-xs ${layerMode === "risk" ? "font-semibold" : ""}`}>
                              {cell.suppressed ? "Suppressed" : cell.riskLevel}
                            </TableCell>
                            <TableCell className={`px-2.5 py-2.5 text-xs tabular-nums ${layerMode === "ndvi" ? "font-semibold" : ""}`}>
                              {formatNdviDisplay(cell)}
                            </TableCell>
                            <TableCell className={`px-2.5 py-2.5 text-xs tabular-nums ${layerMode === "alerts" ? "font-semibold" : ""}`}>
                              {cell.suppressed ? "Suppressed" : cell.activeAlerts}
                            </TableCell>
                          </tr>
                        );
                      })}
                    </TableBody>
                  </TableContainer>
                ) : (
                  <>
                    <div className="overflow-hidden rounded-card border border-border-subtle bg-canvas p-2.5">
                      <svg
                        viewBox="0 0 420 310"
                        role="group"
                        data-command-map="true"
                        aria-label={`Simulated regional grid showing ${layerMeta.label} for ${derived.window.label}`}
                        className="h-auto w-full"
                      >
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
                        <path
                          d="M66 86 L180 42 L348 72 L366 192 L288 272 L140 268 L58 182 Z"
                          fill="var(--bg-subtle)"
                          stroke="var(--border-subtle)"
                          strokeWidth="2"
                        />

                        {derived.cells.map((cell, idx) => {
                          const isActive = cell.id === activeCell?.id;
                          const isFocused = focusedCellId === cell.id;
                          const alertRadius = getMarkerRadius(cell, "alerts", isActive);
                          const markerRadius = getMarkerRadius(cell, layerMode, isActive);
                          const keyCode = String.fromCharCode(65 + idx);
                          const keyX = Math.min(404, Math.max(16, cell.svgX + markerRadius * 0.72));
                          const keyY = Math.min(294, Math.max(16, cell.svgY - markerRadius * 0.72));
                          const placement = labelPlacements.get(cell.id);
                          const ariaLabel = buildCellAriaLabel(
                            cell,
                            layerMode,
                            t.crops[cell.primaryCrop]
                          );

                          return (
                            <g
                              key={cell.id}
                              role="button"
                              tabIndex={0}
                              aria-pressed={isActive}
                              aria-label={ariaLabel}
                              onFocus={() => setFocusedCellId(cell.id)}
                              onBlur={() => setFocusedCellId((id) => (id === cell.id ? null : id))}
                              onClick={() => setActiveCellId(cell.id)}
                              onKeyDown={(e) => {
                                if (e.key === "Enter" || e.key === " ") {
                                  e.preventDefault();
                                  setActiveCellId(cell.id);
                                }
                              }}
                              className="cursor-pointer focus:outline-none"
                            >
                              {isFocused && (
                                <circle
                                  cx={cell.svgX}
                                  cy={cell.svgY}
                                  r={40}
                                  fill="none"
                                  stroke="var(--brand-primary)"
                                  strokeWidth="2.5"
                                  strokeDasharray="5 3"
                                />
                              )}

                              {cell.suppressed ? (
                                <>
                                  <circle
                                    data-risk-shape="suppressed"
                                    cx={cell.svgX}
                                    cy={cell.svgY}
                                    r={isActive ? 30 : 25}
                                    fill="var(--bg-surface)"
                                    fillOpacity="0.85"
                                    stroke="var(--text-secondary)"
                                    strokeWidth={isActive ? 2.5 : 1.5}
                                    strokeDasharray="4 3"
                                  />
                                  <text
                                    x={cell.svgX}
                                    y={cell.svgY + 4}
                                    textAnchor="middle"
                                    fontSize="12.5"
                                    fontWeight="700"
                                    fill="var(--text-secondary)"
                                  >
                                    k&lt;10
                                  </text>
                                </>
                              ) : layerMode === "risk" ? (
                                cell.riskLevel === "high" ? (
                                  <>
                                    <polygon
                                      data-risk-shape="high"
                                      points={renderDiamondPoints(cell.svgX, cell.svgY, isActive ? 34 : 28)}
                                      fill={riskColor("high")}
                                      fillOpacity={isActive ? 0.42 : 0.25}
                                      stroke={riskColor("high")}
                                      strokeWidth={isActive ? 3 : 2}
                                    />
                                    <circle cx={cell.svgX} cy={cell.svgY} r="4.5" fill={riskColor("high")} />
                                  </>
                                ) : cell.riskLevel === "moderate" ? (
                                  <>
                                    <rect
                                      data-risk-shape="moderate"
                                      x={cell.svgX - (isActive ? 28 : 23)}
                                      y={cell.svgY - (isActive ? 28 : 23)}
                                      width={isActive ? 56 : 46}
                                      height={isActive ? 56 : 46}
                                      rx="6"
                                      fill={riskColor("moderate")}
                                      fillOpacity={isActive ? 0.42 : 0.25}
                                      stroke={riskColor("moderate")}
                                      strokeWidth={isActive ? 3 : 2}
                                    />
                                    <circle cx={cell.svgX} cy={cell.svgY} r="4.5" fill={riskColor("moderate")} />
                                  </>
                                ) : (
                                  <>
                                    <circle
                                      data-risk-shape="low"
                                      cx={cell.svgX}
                                      cy={cell.svgY}
                                      r={isActive ? 32 : 26}
                                      fill={riskColor("low")}
                                      fillOpacity={isActive ? 0.42 : 0.25}
                                      stroke={riskColor("low")}
                                      strokeWidth={isActive ? 3 : 2}
                                    />
                                    <circle cx={cell.svgX} cy={cell.svgY} r="4.5" fill={riskColor("low")} />
                                  </>
                                )
                              ) : layerMode === "ndvi" ? (
                                <>
                                  <circle
                                    data-ndvi-status={cell.ndviStatus}
                                    cx={cell.svgX}
                                    cy={cell.svgY}
                                    r={isActive ? 33 : 28}
                                    fill={ndviColor(cell)}
                                    fillOpacity={isActive ? 0.36 : 0.22}
                                    stroke={ndviColor(cell)}
                                    strokeWidth={isActive ? 3 : 2}
                                    strokeDasharray={cell.ndviStatus !== "VALID" ? "4 3" : undefined}
                                  />
                                  <text
                                    x={cell.svgX}
                                    y={cell.svgY + 5}
                                    textAnchor="middle"
                                    fontSize="13"
                                    fontWeight="700"
                                    fill="var(--text-primary)"
                                  >
                                    {getNdviShortBadge(cell)}
                                  </text>
                                </>
                              ) : (
                                <>
                                  <circle
                                    data-alert-count={cell.activeAlerts ?? 0}
                                    cx={cell.svgX}
                                    cy={cell.svgY}
                                    r={alertRadius}
                                    fill={alertColor(cell.activeAlerts)}
                                    fillOpacity={isActive ? 0.42 : 0.24}
                                    stroke={alertColor(cell.activeAlerts)}
                                    strokeWidth={isActive ? 3 : 2}
                                  />
                                  <text
                                    x={cell.svgX}
                                    y={cell.svgY + 5}
                                    textAnchor="middle"
                                    fontSize="14"
                                    fontWeight="700"
                                    fill="var(--text-primary)"
                                  >
                                    {cell.activeAlerts}
                                  </text>
                                </>
                              )}

                              <g className="sm:hidden" aria-hidden="true">
                                <circle
                                  cx={keyX}
                                  cy={keyY}
                                  r="11.5"
                                  fill="var(--brand-primary)"
                                  stroke="var(--bg-canvas)"
                                  strokeWidth="2"
                                />
                                <text
                                  data-cell-key={cell.id}
                                  x={keyX}
                                  y={keyY + 4.5}
                                  textAnchor="middle"
                                  fontSize="13"
                                  fontWeight="700"
                                  fill="var(--brand-primary-fg)"
                                >
                                  {keyCode}
                                </text>
                              </g>

                              <text
                                data-cell-label={cell.id}
                                className="hidden sm:block"
                                x={placement ? placement.x : cell.svgX}
                                y={placement ? placement.y : cell.svgY + 42}
                                textAnchor={placement ? placement.anchor : "middle"}
                                fontSize="14"
                                fontWeight="600"
                                fill="var(--text-primary)"
                                paintOrder="stroke"
                                stroke="var(--bg-canvas)"
                                strokeWidth="3.5"
                                strokeLinejoin="round"
                              >
                                {placement ? placement.text : `${t.crops[cell.primaryCrop]}${cell.suppressed ? " (k<10)" : ` (n=${cell.farmClusterCount})`}`}
                              </text>
                            </g>
                          );
                        })}
                      </svg>
                    </div>

                    {/* Narrow-width keyed cell list paired with A–D markers (A3-02, >= 12 CSS px, keyboard-accessible) */}
                    <div className="flex flex-col gap-2 sm:hidden">
                      <p className="text-xs font-semibold text-ink-secondary">
                        {t.command.narrowCellsHeading}
                      </p>
                      <div
                        role="group"
                        aria-label={t.command.narrowCellsAria}
                        className="flex flex-col gap-1.5"
                      >
                        {derived.cells.map((cell, idx) => {
                          const isActive = cell.id === activeCell?.id;
                          const keyCode = String.fromCharCode(65 + idx);
                          const valueText = cell.suppressed
                            ? "Suppressed (k < 10)"
                            : layerMode === "ndvi"
                              ? `NDVI ${formatNdviDisplay(cell)}`
                              : layerMode === "alerts"
                                ? `${cell.activeAlerts ?? 0} ${(cell.activeAlerts ?? 0) === 1 ? "alert" : "alerts"}`
                                : `${cell.riskLevel} risk`;
                          return (
                            <button
                              key={`key-${cell.id}`}
                              type="button"
                              data-narrow-cell-item={cell.id}
                              aria-pressed={isActive}
                              onClick={() => setActiveCellId(cell.id)}
                              className={`flex min-h-[44px] w-full items-center gap-2.5 rounded-input border px-3 py-2 text-left text-[13px] transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-primary ${
                                isActive
                                  ? "border-brand-primary bg-subtle font-semibold text-ink-primary"
                                  : "border-border-subtle bg-surface text-ink-primary hover:bg-subtle"
                              }`}
                            >
                              <span
                                aria-hidden="true"
                                className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-brand-primary text-xs font-bold text-brand-primary-fg"
                              >
                                {keyCode}
                              </span>
                              <span className="min-w-0 flex-1 leading-snug">
                                <span className="font-medium text-ink-primary">{t.crops[cell.primaryCrop]}</span>
                                <span className="text-ink-secondary">
                                  {cell.suppressed ? "" : ` · n=${cell.farmClusterCount}`}
                                </span>
                                <span className="block text-xs text-ink-secondary">{cell.regionName}</span>
                              </span>
                              <span className="shrink-0 text-right text-xs font-semibold tabular-nums text-ink-primary">
                                {valueText}
                              </span>
                            </button>
                          );
                        })}
                      </div>
                    </div>

                    {/* Layer-Specific Legend with Matching Shapes + Text */}
                    <div className="flex flex-wrap items-center justify-between gap-2 rounded-input border border-border-subtle bg-subtle px-3 py-2 text-xs text-ink-secondary">
                      {layerMode === "risk" ? (
                        <div className="flex flex-wrap items-center gap-3">
                          <span className="inline-flex items-center gap-1.5">
                            <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
                              <circle cx="6" cy="6" r="5" fill="var(--status-healthy)" />
                            </svg>
                            Low risk
                          </span>
                          <span className="inline-flex items-center gap-1.5">
                            <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
                              <rect x="1" y="1" width="10" height="10" rx="2" fill="var(--status-warning)" />
                            </svg>
                            Moderate risk
                          </span>
                          <span className="inline-flex items-center gap-1.5">
                            <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
                              <polygon points="6,1 11,6 6,11 1,6" fill="var(--status-danger)" />
                            </svg>
                            High risk
                          </span>
                          <span className="inline-flex items-center gap-1.5">
                            <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
                              <circle cx="6" cy="6" r="5" fill="none" stroke="var(--text-secondary)" strokeWidth="1.5" strokeDasharray="2 2" />
                            </svg>
                            Suppressed (k &lt; 10)
                          </span>
                        </div>
                      ) : layerMode === "ndvi" ? (
                        <div className="flex flex-wrap items-center gap-3">
                          <span className="inline-flex items-center gap-1.5">
                            <span aria-hidden="true" className="h-2.5 w-2.5 rounded-full bg-status-healthy" />
                            NDVI ≥ 0.62
                          </span>
                          <span className="inline-flex items-center gap-1.5">
                            <span aria-hidden="true" className="h-2.5 w-2.5 rounded-full bg-brand-accent" />
                            0.50–0.61
                          </span>
                          <span className="inline-flex items-center gap-1.5">
                            <span aria-hidden="true" className="h-2.5 w-2.5 rounded-full border border-dashed border-status-warning" />
                            Cloud-excluded (&lt; 70% clear)
                          </span>
                          <span className="inline-flex items-center gap-1.5">
                            <span aria-hidden="true" className="h-2.5 w-2.5 rounded-full border border-dashed border-ink-secondary" />
                            No observation / k &lt; 10
                          </span>
                        </div>
                      ) : (
                        <div className="flex flex-wrap items-center gap-3">
                          <span className="inline-flex items-center gap-1.5">
                            <span aria-hidden="true" className="h-2.5 w-2.5 rounded-full bg-status-healthy" />
                            0 alerts (clear)
                          </span>
                          <span className="inline-flex items-center gap-1.5">
                            <span aria-hidden="true" className="h-2.5 w-2.5 rounded-full bg-status-warning" />
                            1–2 alerts
                          </span>
                          <span className="inline-flex items-center gap-1.5">
                            <span aria-hidden="true" className="h-2.5 w-2.5 rounded-full bg-status-danger" />
                            3+ alerts
                          </span>
                          <span className="inline-flex items-center gap-1.5">
                            <span aria-hidden="true" className="h-2.5 w-2.5 rounded-full border border-dashed border-ink-secondary" />
                            Suppressed (k &lt; 10)
                          </span>
                        </div>
                      )}
                      <span>Heuristic preview · No private coordinates</span>
                    </div>
                  </>
                )}
              </CardContent>
            </Card>
          </section>

          {/* Right Contextual Analytics Drawer */}
          <section
            className={`flex flex-col gap-4 ${isTable ? "xl:col-span-3" : "xl:col-span-4"}`}
            aria-label="Selected cell analytics"
          >
            {derived.unavailable ? (
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">No active {derived.provenance} cell</CardTitle>
                  <CardDescription>
                    Synthetic metrics and trend curves are cleared whenever provenance is switched away from SIMULATED.
                  </CardDescription>
                </CardHeader>
              </Card>
            ) : activeCell?.suppressed ? (
              <Card className="border-dashed">
                <CardHeader>
                  <div className="flex items-center justify-between gap-2">
                    <CardTitle className="text-base">{activeCell.regionName}</CardTitle>
                    <Badge variant="neutral">Suppressed</Badge>
                  </div>
                  <CardDescription>
                    Suppressed (k &lt; 10) — fewer than 10 distinct farms contributed in {derived.window.shortLabel}. Counts, risk tier, alerts, and vegetation series are withheld to protect farm privacy.
                  </CardDescription>
                </CardHeader>
              </Card>
            ) : activeCell ? (
              <>
                <div className="grid grid-cols-2 gap-3">
                  <MetricCard
                    label="Farms (k ≥ 10)"
                    value={activeCell.farmClusterCount}
                    provenance="SIMULATED"
                  />
                  <MetricCard
                    label="Active Alerts"
                    value={activeCell.activeAlerts}
                    sublabel={derived.window.shortLabel}
                    provenance="SIMULATED"
                  />
                </div>
                <Card>
                  <CardHeader>
                    <div className="flex flex-wrap items-center justify-between gap-2">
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
                      <strong className="font-semibold text-ink-primary tabular-nums">
                        {formatNdviDisplay(activeCell)}
                      </strong>
                    </CardDescription>
                  </CardHeader>
                </Card>
                <NdviTrendChart
                  title={`${activeCell.regionName} (${derived.window.shortLabel})`}
                  subtitle={`Cell-specific scenes · ${derived.window.start} to ${derived.window.end}`}
                  points={activeCell.ndviSeries}
                  emptyMessage={
                    activeCell.ndviStatus === "CLOUD_EXCLUDED"
                      ? "Cloud-excluded: all scenes in this window fell below 70% clear pixels."
                      : "No observation ingested for this cell in the selected window."
                  }
                  isSimulated
                />
              </>
            ) : null}
          </section>
        </div>
      </div>
    </AppShell>
  );
}
