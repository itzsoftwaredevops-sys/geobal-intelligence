import type { DatasetRegistryEntry, ModelRegistryEntry } from "@geobal/shared-types";

export const MODEL_REGISTRY_BASELINE: ModelRegistryEntry[] = [
  {
    id: "mdl-cv-maize",
    engine: "CropVision",
    scope: "Maize (Zea mays)",
    modelVersion: "none",
    lifecycleStage: "NOT_TRAINED",
    independentEvalStatus: "Not yet executed",
    macroF1: null,
    accuracy: null,
    notes: "API contract must return NOT_TRAINED until verified datasets & evaluation pass."
  },
  {
    id: "mdl-cv-rice",
    engine: "CropVision",
    scope: "Rice (Oryza sativa / O. glaberrima)",
    modelVersion: "none",
    lifecycleStage: "NOT_TRAINED",
    independentEvalStatus: "Not yet executed",
    macroF1: null,
    accuracy: null,
    notes: "API contract must return NOT_TRAINED."
  },
  {
    id: "mdl-cv-sorghum",
    engine: "CropVision",
    scope: "Sorghum (Sorghum bicolor)",
    modelVersion: "none",
    lifecycleStage: "NOT_TRAINED",
    independentEvalStatus: "Not yet executed",
    macroF1: null,
    accuracy: null,
    notes: "API contract must return NOT_TRAINED."
  },
  {
    id: "mdl-pest-regional",
    engine: "PestRisk",
    scope: "Regional environmental risk",
    modelVersion: "none",
    lifecycleStage: "NOT_TRAINED",
    independentEvalStatus: "Not yet executed",
    macroF1: null,
    accuracy: null,
    notes: "Interpretable weather and crop-stage heuristics pending calibration."
  }
];

export const DATASET_CANDIDATES: DatasetRegistryEntry[] = [
  {
    id: "ds-plantvillage",
    name: "PlantVillage",
    cropsCovered: "Maize (check Rice/Sorghum gaps)",
    captureType: "Lab / uniform background",
    licenseStatus: "PENDING_LICENSE_VERIFICATION_AND_APPROVAL",
    downloadedBytes: 0,
    domainShiftNotes: "Severe lab-to-field domain shift; cannot serve as sole field validation benchmark."
  },
  {
    id: "ds-plantdoc",
    name: "PlantDoc",
    cropsCovered: "Multiple (verify Maize/Rice coverage)",
    captureType: "Web-scraped real-world photos",
    licenseStatus: "PENDING_LICENSE_VERIFICATION_AND_APPROVAL",
    downloadedBytes: 0,
    domainShiftNotes: "Noisy labels and missing geolocation/agronomic confirmation."
  },
  {
    id: "ds-cgiar",
    name: "CGIAR / IITA / FAO Open Datasets",
    cropsCovered: "Maize, Rice, Sorghum (region-specific)",
    captureType: "Field research plots",
    licenseStatus: "PENDING_LICENSE_VERIFICATION_AND_APPROVAL",
    downloadedBytes: 0,
    domainShiftNotes: "Verify per-dataset commercial, redistribution, and attribution terms."
  },
  {
    id: "ds-geobal-pilot",
    name: "GEOBAL Pilot Field Observations",
    cropsCovered: "Maize, Rice, Sorghum (target)",
    captureType: "Smartphone real-field capture",
    licenseStatus: "NOT_YET_COLLECTED",
    downloadedBytes: 0,
    domainShiftNotes: "Requires farmer consent, GPS anonymization, and dual-annotator agronomist review."
  }
];
