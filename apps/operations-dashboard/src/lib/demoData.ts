import type { FieldRecord, NdviPoint, ObservationRecord } from "@geobal/shared-types";

export const SIMULATED_OBSERVATIONS: ObservationRecord[] = [
  {
    id: "sim-obs-101",
    farmName: "Demo Cooperative Farm A",
    fieldName: "East Ridge Maize Block",
    region: "Kano (Demo)",
    crop: "maize",
    submittedBy: "Extension Agent (Demo)",
    observedAt: "2026-12-22 09:15 UTC",
    symptomSummary: "Possible chlorotic streaking along lower leaf margins; no confirmation yet.",
    imageQualityScore: 0.88,
    cropVisionStatus: "NOT_TRAINED",
    diagnosisStatus: "POSSIBLE_SYMPTOM",
    severity: "moderate",
    confidencePct: null,
    linkedWeatherSummary: "28°C · 64% RH · 4mm rain (24h, SIMULATED)",
    linkedNdvi: 0.64,
    isSimulated: true
  },
  {
    id: "sim-obs-102",
    farmName: "Demo Fadama Rice Group B",
    fieldName: "River Bend Lowland",
    region: "Kebbi (Demo)",
    crop: "rice",
    submittedBy: "Lead Farmer (Demo)",
    observedAt: "2026-12-22 07:40 UTC",
    symptomSummary: "Irregular brown spotting on older leaves near bund edge.",
    imageQualityScore: 0.61,
    cropVisionStatus: "UNCERTAIN_HUMAN_REVIEW_REQUIRED",
    diagnosisStatus: "UNCERTAIN",
    severity: "high",
    confidencePct: 44,
    linkedWeatherSummary: "31°C · 79% RH · 18mm rain (48h, SIMULATED)",
    linkedNdvi: null,
    isSimulated: true
  },
  {
    id: "sim-obs-103",
    farmName: "Demo Dryland Sorghum C",
    fieldName: "North Terrace Plot",
    region: "Kaduna (Demo)",
    crop: "sorghum",
    submittedBy: "Field Scout (Demo)",
    observedAt: "2026-12-21 16:05 UTC",
    symptomSummary: "Mild leaf curling during midday heat; soil moisture check advised.",
    imageQualityScore: 0.92,
    cropVisionStatus: "NOT_TRAINED",
    diagnosisStatus: "POSSIBLE_SYMPTOM",
    severity: "low",
    confidencePct: null,
    linkedWeatherSummary: "35°C · 34% RH · 0mm rain (7d, SIMULATED)",
    linkedNdvi: 0.51,
    isSimulated: true
  }
];

export const SIMULATED_REGISTRY_FIELDS: FieldRecord[] = [
  {
    id: "sim-rf-1",
    farmId: "sim-f-1",
    farmName: "Demo Cooperative Farm A",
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
    id: "sim-rf-2",
    farmId: "sim-f-2",
    farmName: "Demo Fadama Rice Group B",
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
  },
  {
    id: "sim-rf-3",
    farmId: "sim-f-3",
    farmName: "Demo Dryland Sorghum C",
    name: "North Terrace Plot",
    crop: "sorghum",
    variety: "SAMSORG (example)",
    areaHa: 3.1,
    stageLabel: "Booting",
    plantingDate: "2026-06-25",
    geometryType: "Point",
    lastNdvi: 0.51,
    cloudCoverPct: 19,
    isSimulated: true
  }
];

export const SIMULATED_NDVI_SERIES: NdviPoint[] = [
  { date: "2026-10-05", ndvi: 0.42, cloudMasked: false, validPixelPct: 91 },
  { date: "2026-10-20", ndvi: 0.51, cloudMasked: false, validPixelPct: 86 },
  { date: "2026-11-04", ndvi: null, cloudMasked: true, validPixelPct: 34 },
  { date: "2026-11-19", ndvi: 0.62, cloudMasked: false, validPixelPct: 88 },
  { date: "2026-12-04", ndvi: 0.66, cloudMasked: false, validPixelPct: 93 },
  { date: "2026-12-19", ndvi: 0.64, cloudMasked: false, validPixelPct: 82 }
];
