export type UserRole =
  | "FARMER"
  | "FARM_MANAGER"
  | "EXTENSION_OFFICER"
  | "AGRONOMIST"
  | "RESEARCHER"
  | "ORGANIZATION_ADMIN"
  | "COUNTRY_ADMIN"
  | "GLOBAL_ADMIN";

export type SupportedLocale = "en" | "ha" | "yo" | "ig" | "fr";

export type ThemeMode = "light" | "dark";

export type CropCode = "maize" | "rice" | "sorghum";

export type CropVisionStatus =
  | "PREDICTED"
  | "UNCERTAIN_HUMAN_REVIEW_REQUIRED"
  | "NOT_TRAINED"
  | "MODEL_UNAVAILABLE";

export type DiagnosisStatus =
  | "POSSIBLE_SYMPTOM"
  | "AI_SCREENING"
  | "UNCERTAIN"
  | "EXPERT_CONFIRMED"
  | "REJECTED";

export type ProvenanceClass =
  | "OBSERVED"
  | "MODEL_ESTIMATE"
  | "FORECAST"
  | "SIMULATED";

export type SyncStatus =
  | "SYNCED"
  | "PENDING_UPLOAD"
  | "SYNC_FAILED"
  | "OFFLINE_CACHED";

export type ExpertReviewDecision =
  | "CONFIRM"
  | "RECLASSIFY"
  | "REJECT"
  | "NEEDS_MORE_DATA";

export type UiPreviewState = "ready" | "loading" | "empty" | "error";

export type SeverityLevel = "low" | "moderate" | "high" | "critical";

export type ModelLifecycleStage =
  | "NOT_TRAINED"
  | "EXPERIMENT"
  | "CANDIDATE"
  | "STAGING"
  | "PRODUCTION"
  | "ARCHIVED";

export type DatasetLicenseStatus =
  | "PENDING_LICENSE_VERIFICATION_AND_APPROVAL"
  | "VERIFIED_APPROVED"
  | "NOT_YET_COLLECTED"
  | "RESTRICTED";

export interface FarmRecord {
  id: string;
  name: string;
  ownerName: string;
  countryCode: string;
  adminRegion: string;
  totalAreaHa: number;
  fieldCount: number;
  activeCrops: CropCode[];
  syncStatus: SyncStatus;
  isSimulated: boolean;
}

export interface FieldRecord {
  id: string;
  farmId: string;
  farmName: string;
  name: string;
  crop: CropCode;
  variety: string;
  areaHa: number;
  stageLabel: string;
  plantingDate: string;
  geometryType: "Point" | "Polygon";
  lastNdvi: number | null;
  cloudCoverPct: number | null;
  isSimulated: boolean;
}

export interface ObservationRecord {
  id: string;
  farmName: string;
  fieldName: string;
  region: string;
  crop: CropCode;
  submittedBy: string;
  observedAt: string;
  symptomSummary: string;
  imageQualityScore: number;
  cropVisionStatus: CropVisionStatus;
  diagnosisStatus: DiagnosisStatus;
  severity: SeverityLevel;
  confidencePct: number | null;
  linkedWeatherSummary: string;
  linkedNdvi: number | null;
  isSimulated: boolean;
}

export interface AlertRecord {
  id: string;
  category: "WEATHER" | "PEST_RISK" | "DISEASE_SURVEILLANCE" | "SYNC";
  severity: SeverityLevel;
  title: string;
  message: string;
  region: string;
  issuedAt: string;
  provenance: ProvenanceClass;
  isSimulated: boolean;
}

export interface NdviPoint {
  date: string;
  ndvi: number | null;
  cloudMasked: boolean;
  validPixelPct: number;
}

export interface RegionalRiskCell {
  id: string;
  regionName: string;
  countryCode: string;
  farmClusterCount: number;
  kAnonymityThreshold: number;
  primaryCrop: CropCode;
  riskLevel: SeverityLevel;
  meanNdvi: number | null;
  activeAlerts: number;
  provenance: ProvenanceClass;
  svgX: number;
  svgY: number;
  isSimulated: boolean;
}

export interface DatasetRegistryEntry {
  id: string;
  name: string;
  cropsCovered: string;
  captureType: string;
  licenseStatus: DatasetLicenseStatus;
  downloadedBytes: number;
  domainShiftNotes: string;
}

export interface ModelRegistryEntry {
  id: string;
  engine: "CropVision" | "PestRisk";
  scope: string;
  modelVersion: string;
  lifecycleStage: ModelLifecycleStage;
  independentEvalStatus: string;
  macroF1: number | null;
  accuracy: number | null;
  notes: string;
}

export interface ConfusionMatrixData {
  labels: string[];
  matrix: number[][];
  evalType: string;
  sampleCount: number;
  modelVersion: string;
}
