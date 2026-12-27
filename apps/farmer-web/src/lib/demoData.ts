import type { AlertRecord, FarmRecord, FieldRecord, SyncStatus } from "@geobal/shared-types";

export const SIMULATED_FARMS: FarmRecord[] = [
  {
    id: "sim-farm-01",
    name: "Kano North Cooperative Plot (Demo)",
    ownerName: "Sample Grower A",
    countryCode: "NG",
    adminRegion: "Kano (Demo)",
    totalAreaHa: 3.4,
    fieldCount: 2,
    activeCrops: ["maize", "sorghum"],
    syncStatus: "SYNCED",
    isSimulated: true
  },
  {
    id: "sim-farm-02",
    name: "Kebbi Fadama Rice Parcel (Demo)",
    ownerName: "Sample Grower B",
    countryCode: "NG",
    adminRegion: "Kebbi (Demo)",
    totalAreaHa: 1.8,
    fieldCount: 1,
    activeCrops: ["rice"],
    syncStatus: "PENDING_UPLOAD",
    isSimulated: true
  }
];

export const SIMULATED_FIELDS: FieldRecord[] = [
  {
    id: "sim-field-01",
    farmId: "sim-farm-01",
    farmName: "Kano North Cooperative Plot (Demo)",
    name: "East Ridge Maize Block",
    crop: "maize",
    variety: "SAMMAZ (example)",
    areaHa: 2.0,
    stageLabel: "Vegetative (V6)",
    plantingDate: "2026-06-14",
    geometryType: "Polygon",
    lastNdvi: 0.64,
    cloudCoverPct: 12,
    isSimulated: true
  },
  {
    id: "sim-field-02",
    farmId: "sim-farm-01",
    farmName: "Kano North Cooperative Plot (Demo)",
    name: "South Dryland Sorghum",
    crop: "sorghum",
    variety: "SAMSORG (example)",
    areaHa: 1.4,
    stageLabel: "Booting",
    plantingDate: "2026-06-22",
    geometryType: "Point",
    lastNdvi: 0.51,
    cloudCoverPct: 24,
    isSimulated: true
  },
  {
    id: "sim-field-03",
    farmId: "sim-farm-02",
    farmName: "Kebbi Fadama Rice Parcel (Demo)",
    name: "River Bend Lowland",
    crop: "rice",
    variety: "FARO (example)",
    areaHa: 1.8,
    stageLabel: "Tillering",
    plantingDate: "2026-07-02",
    geometryType: "Polygon",
    lastNdvi: null,
    cloudCoverPct: 68,
    isSimulated: true
  }
];

export const SIMULATED_ALERTS: AlertRecord[] = [
  {
    id: "sim-alert-01",
    category: "WEATHER",
    severity: "moderate",
    title: "Forecast rainfall window (Demo)",
    message: "Example AgroClimate alert: moderate rainfall forecast in next 48 hours. Live weather service is currently inactive; sample forecast shown.",
    region: "Kano (Demo)",
    issuedAt: "2026-12-22 08:00 UTC",
    provenance: "SIMULATED",
    isSimulated: true
  }
];

export const OFFLINE_KNOWLEDGE_CARDS = [
  {
    id: "kb-maize-1",
    crop: "maize" as const,
    title: "Scouting maize leaves safely",
    source: "Offline Agronomy Reference (Draft — Pending expert agronomy review)",
    summary: "Inspect upper and lower leaf surfaces on 10–15 plants across a W-pattern. Photograph affected and healthy leaves in even daylight before requesting agronomist review."
  },
  {
    id: "kb-rice-1",
    crop: "rice" as const,
    title: "Water stress vs biotic symptoms in rice",
    source: "Offline Agronomy Reference (Draft — Pending expert agronomy review)",
    summary: "Uniform yellowing or leaf rolling across dry spots often reflects water or nutrient stress. Record field standing-water status alongside photographs."
  },
  {
    id: "kb-sorghum-1",
    crop: "sorghum" as const,
    title: "Recording sorghum growth stages",
    source: "Offline Agronomy Reference (Draft — Pending expert agronomy review)",
    summary: "Log emergence, vegetative growth, booting, flowering, and grain fill dates to improve seasonal calendar comparisons and weather-aware advisory."
  }
];

export const SIMULATED_SYNC_QUEUE: Array<{
  id: string;
  label: string;
  status: SyncStatus;
  queuedAt: string;
}> = [
  {
    id: "sim-q-01",
    label: "Field observation draft — River Bend Lowland",
    status: "PENDING_UPLOAD",
    queuedAt: "2026-12-22 11:20 UTC"
  }
];
