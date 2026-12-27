import type { CropCode, NdviPoint, ProvenanceClass } from "@geobal/shared-types";

export type CommandRiskLevel = "low" | "moderate" | "high";
export type CommandLayer = "risk" | "ndvi" | "alerts";
export type CommandWindowId = "30d" | "90d" | "season";
export type NdviStatus = "VALID" | "CLOUD_EXCLUDED" | "MISSING";

export const COMMAND_K_THRESHOLD = 10;
export const COMMAND_REFERENCE_DATE = "2026-12-20";

export interface CommandWindowMeta {
  id: CommandWindowId;
  start: string;
  end: string;
  shortLabel: string;
  optionLabel: string;
  label: string;
}

export const COMMAND_WINDOWS: Record<CommandWindowId, CommandWindowMeta> = {
  "30d": {
    id: "30d",
    start: "2026-11-21",
    end: "2026-12-20",
    shortLabel: "30d",
    optionLabel: "Last 30 days",
    label: "Last 30 days (Nov 21–Dec 20, 2026 · Sample data)"
  },
  "90d": {
    id: "90d",
    start: "2026-09-22",
    end: "2026-12-20",
    shortLabel: "90d",
    optionLabel: "Last 90 days",
    label: "Last 90 days (Sep 22–Dec 20, 2026 · Sample data)"
  },
  season: {
    id: "season",
    start: "2026-06-01",
    end: "2026-12-20",
    shortLabel: "Season",
    optionLabel: "2026 Season",
    label: "2026 Season (Jun 1–Dec 20, 2026 · Sample data)"
  }
};

export const COMMAND_LAYERS: Record<
  CommandLayer,
  { id: CommandLayer; optionLabel: string; label: string; shortLabel: string; unitLabel: string }
> = {
  risk: {
    id: "risk",
    optionLabel: "Risk clusters",
    label: "Risk clusters (heuristic)",
    shortLabel: "Risk",
    unitLabel: "heuristic risk tier"
  },
  ndvi: {
    id: "ndvi",
    optionLabel: "Mean NDVI",
    label: "Mean NDVI (clear pixels ≥ 70%)",
    shortLabel: "NDVI",
    unitLabel: "NDVI index (0.00–1.00)"
  },
  alerts: {
    id: "alerts",
    optionLabel: "Active alerts",
    label: "Active alert count",
    shortLabel: "Alerts",
    unitLabel: "active alerts"
  }
};

interface SyntheticAlertEvent {
  date: string;
  windowOnly?: boolean;
}

interface SyntheticCellSource {
  id: string;
  regionName: string;
  countryCode: string;
  primaryCrop: CropCode;
  svgX: number;
  svgY: number;
  /** Pre-aggregated distinct farm counts per reporting window (zero raw farm records). */
  distinctFarmsByWindow: Record<CommandWindowId, number>;
  /** Heuristic risk tier per window before k-anonymity gate. */
  riskByWindow: Record<CommandWindowId, CommandRiskLevel>;
  /** Synthetic alert timestamps to verify exact window boundary filtering. */
  alertDates: readonly SyntheticAlertEvent[];
  /** Cell-specific cloud-masked vegetation scenes exercising exact window boundaries. */
  ndviScenes: readonly NdviPoint[];
}

/**
 * Deterministic pre-aggregated coarse cells for Milestone A.1.
 * Boundary test dates exercised:
 * - 30d window: 2026-11-21 (in) vs 2026-11-20 (out)
 * - 90d window: 2026-09-22 (in) vs 2026-09-21 (out)
 * - season window: 2026-06-01 (in) vs 2026-05-31 (out)
 */
const SYNTHETIC_CELL_SOURCES: readonly SyntheticCellSource[] = [
  {
    id: "cell-ng-nw",
    regionName: "Northwest Savannah (Demo Cell)",
    countryCode: "NG",
    primaryCrop: "sorghum",
    svgX: 118,
    svgY: 102,
    distinctFarmsByWindow: { "30d": 18, "90d": 48, season: 54 },
    riskByWindow: { "30d": "moderate", "90d": "moderate", season: "low" },
    alertDates: [
      { date: "2026-12-08" }, // in 30d, 90d, season
      { date: "2026-11-20" }, // outside 30d, in 90d & season
      { date: "2026-07-15" }  // outside 90d, in season
    ],
    ndviScenes: [
      { date: "2026-05-31", ndvi: 0.41, cloudMasked: false, validPixelPct: 86 }, // outside season
      { date: "2026-06-01", ndvi: 0.62, cloudMasked: false, validPixelPct: 91 }, // exact season start
      { date: "2026-08-18", ndvi: 0.60, cloudMasked: false, validPixelPct: 84 },
      { date: "2026-09-21", ndvi: 0.59, cloudMasked: false, validPixelPct: 88 }, // outside 90d
      { date: "2026-09-22", ndvi: 0.57, cloudMasked: false, validPixelPct: 89 }, // exact 90d start
      { date: "2026-10-28", ndvi: null, cloudMasked: true, validPixelPct: 38 },
      { date: "2026-11-21", ndvi: 0.52, cloudMasked: false, validPixelPct: 83 }, // exact 30d start
      { date: "2026-12-12", ndvi: 0.50, cloudMasked: false, validPixelPct: 90 }
    ]
  },
  {
    id: "cell-ng-nc",
    regionName: "North Central Belt (Demo Cell)",
    countryCode: "NG",
    primaryCrop: "maize",
    svgX: 222,
    svgY: 162,
    distinctFarmsByWindow: { "30d": 22, "90d": 64, season: 72 },
    riskByWindow: { "30d": "low", "90d": "low", season: "moderate" },
    // 0 alerts in 30d (genuine zero), 1 in 90d, 2 in season
    alertDates: [
      { date: "2026-10-14" },
      { date: "2026-08-03" }
    ],
    ndviScenes: [
      { date: "2026-06-10", ndvi: 0.56, cloudMasked: false, validPixelPct: 82 },
      { date: "2026-07-24", ndvi: 0.61, cloudMasked: false, validPixelPct: 85 },
      { date: "2026-09-26", ndvi: 0.63, cloudMasked: false, validPixelPct: 88 },
      { date: "2026-11-05", ndvi: 0.66, cloudMasked: false, validPixelPct: 92 },
      { date: "2026-11-25", ndvi: 0.68, cloudMasked: false, validPixelPct: 90 },
      { date: "2026-12-14", ndvi: 0.70, cloudMasked: false, validPixelPct: 94 }
    ]
  },
  {
    id: "cell-ng-river",
    regionName: "Fadama Lowland Basin (Demo Cell)",
    countryCode: "NG",
    primaryCrop: "rice",
    svgX: 168,
    svgY: 216,
    distinctFarmsByWindow: { "30d": 14, "90d": 31, season: 39 },
    riskByWindow: { "30d": "high", "90d": "high", season: "moderate" },
    alertDates: [
      { date: "2026-12-16" },
      { date: "2026-12-03" },
      { date: "2026-11-22" },
      { date: "2026-10-09" },
      { date: "2026-07-29" }
    ],
    ndviScenes: [
      { date: "2026-06-14", ndvi: 0.55, cloudMasked: false, validPixelPct: 81 },
      { date: "2026-08-08", ndvi: 0.51, cloudMasked: false, validPixelPct: 79 },
      { date: "2026-10-02", ndvi: 0.46, cloudMasked: false, validPixelPct: 76 },
      { date: "2026-11-01", ndvi: 0.42, cloudMasked: false, validPixelPct: 74 },
      // 30d window contains ONLY cloud-excluded scenes (< 70% clear pixels)
      { date: "2026-11-28", ndvi: null, cloudMasked: true, validPixelPct: 32 },
      { date: "2026-12-10", ndvi: null, cloudMasked: true, validPixelPct: 44 }
    ]
  },
  {
    id: "cell-ng-east",
    regionName: "Northeast Dryland Strip (Demo Cell)",
    countryCode: "NG",
    primaryCrop: "sorghum",
    svgX: 306,
    svgY: 112,
    // 30d = 9 (SUPPRESSED, k < 10), 90d = 10 (ELIGIBLE threshold boundary), season = 16
    distinctFarmsByWindow: { "30d": 9, "90d": 10, season: 16 },
    riskByWindow: { "30d": "high", "90d": "low", season: "moderate" },
    alertDates: [
      { date: "2026-12-05" }, // masked in 30d because k=9 < 10
      { date: "2026-06-22" }  // visible in season (1 alert); 90d only has Dec 05? Let's omit Dec 05 in 90d? No, keep truthful window rule:
    ],
    // 90d has NO ingested satellite scenes (MISSING -> "No observation"), season has June scene
    ndviScenes: [
      { date: "2026-06-18", ndvi: 0.46, cloudMasked: false, validPixelPct: 87 },
      { date: "2026-08-22", ndvi: 0.46, cloudMasked: false, validPixelPct: 82 }
    ]
  }
];

export interface DerivedCommandCell {
  id: string;
  regionName: string;
  countryCode: string;
  primaryCrop: CropCode;
  svgX: number;
  svgY: number;
  suppressed: boolean;
  farmClusterCount: number | null;
  riskLevel: CommandRiskLevel | null;
  meanNdvi: number | null;
  ndviStatus: NdviStatus | "SUPPRESSED";
  activeAlerts: number | null;
  ndviSeries: NdviPoint[];
  provenance: ProvenanceClass;
  isSimulated: true;
}

export interface CommandDerivedView {
  unavailable: boolean;
  provenance: ProvenanceClass;
  layer: CommandLayer;
  window: CommandWindowMeta;
  cells: DerivedCommandCell[];
  activeCell: DerivedCommandCell | null;
  suppressedCount: number;
}

function inWindow(isoDate: string, win: CommandWindowMeta): boolean {
  return isoDate >= win.start && isoDate <= win.end;
}

function meanOf(nums: number[]): number | null {
  if (nums.length === 0) return null;
  const avg = nums.reduce((acc, n) => acc + n, 0) / nums.length;
  return Math.round(avg * 100) / 100;
}

export function deriveCommandView(params: {
  crop: string;
  provenance: ProvenanceClass;
  layer: CommandLayer;
  timeWindow: CommandWindowId;
  activeCellId: string;
}): CommandDerivedView {
  const win = COMMAND_WINDOWS[params.timeWindow];

  if (params.provenance !== "SIMULATED") {
    return {
      unavailable: true,
      provenance: params.provenance,
      layer: params.layer,
      window: win,
      cells: [],
      activeCell: null,
      suppressedCount: 0
    };
  }

  const filtered = SYNTHETIC_CELL_SOURCES.filter((src) =>
    params.crop === "all" ? true : src.primaryCrop === params.crop
  );

  const cells: DerivedCommandCell[] = filtered.map((src) => {
    const farmCount = src.distinctFarmsByWindow[params.timeWindow];
    if (farmCount < COMMAND_K_THRESHOLD) {
      // Strictly strip every metric, series, and risk value before leaving the selector.
      return {
        id: src.id,
        regionName: src.regionName,
        countryCode: src.countryCode,
        primaryCrop: src.primaryCrop,
        svgX: src.svgX,
        svgY: src.svgY,
        suppressed: true,
        farmClusterCount: null,
        riskLevel: null,
        meanNdvi: null,
        ndviStatus: "SUPPRESSED",
        activeAlerts: null,
        ndviSeries: [],
        provenance: "SIMULATED",
        isSimulated: true
      };
    }

    const windowScenes = src.ndviScenes.filter((s) => inWindow(s.date, win));
    const validNdvi = windowScenes
      .filter((s) => !s.cloudMasked && s.ndvi !== null)
      .map((s) => s.ndvi as number);

    let ndviStatus: NdviStatus = "MISSING";
    if (validNdvi.length > 0) ndviStatus = "VALID";
    else if (windowScenes.some((s) => s.cloudMasked)) ndviStatus = "CLOUD_EXCLUDED";

    const alertCount = src.alertDates.filter((a) => inWindow(a.date, win)).length;

    return {
      id: src.id,
      regionName: src.regionName,
      countryCode: src.countryCode,
      primaryCrop: src.primaryCrop,
      svgX: src.svgX,
      svgY: src.svgY,
      suppressed: false,
      farmClusterCount: farmCount,
      riskLevel: src.riskByWindow[params.timeWindow],
      meanNdvi: meanOf(validNdvi),
      ndviStatus,
      activeAlerts: alertCount,
      ndviSeries: windowScenes,
      provenance: "SIMULATED",
      isSimulated: true
    };
  });

  const activeCell =
    cells.find((c) => c.id === params.activeCellId) ??
    cells.find((c) => !c.suppressed) ??
    cells[0] ??
    null;

  return {
    unavailable: false,
    provenance: "SIMULATED",
    layer: params.layer,
    window: win,
    cells,
    activeCell,
    suppressedCount: cells.filter((c) => c.suppressed).length
  };
}

export function formatNdviDisplay(cell: DerivedCommandCell): string {
  if (cell.suppressed || cell.ndviStatus === "SUPPRESSED") return "Suppressed (k < 10)";
  if (cell.ndviStatus === "CLOUD_EXCLUDED") return "Cloud-excluded";
  if (cell.ndviStatus === "MISSING" || cell.meanNdvi === null) return "No observation";
  return cell.meanNdvi.toFixed(2);
}

export function getNdviShortBadge(cell: DerivedCommandCell): string {
  if (cell.suppressed || cell.ndviStatus === "SUPPRESSED") return "k<10";
  if (cell.ndviStatus === "CLOUD_EXCLUDED") return "Cloud";
  if (cell.ndviStatus === "MISSING" || cell.meanNdvi === null) return "N/A";
  return cell.meanNdvi.toFixed(2);
}
