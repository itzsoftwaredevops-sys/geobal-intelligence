import type { TranslationDictionary } from "../types";

export const en: TranslationDictionary = {
  brand: {
    name: "GEOBAL INTELLIGENCE",
    tagline: "Intelligence for Every Farm. Security for Every Harvest.",
    farmerApp: "GEOBAL FARMER",
    operationsApp: "GEOBAL OPERATIONS",
    commandApp: "GEOBAL COMMAND",
    researchApp: "GEOBAL RESEARCH"
  },
  common: {
    language: "Language",
    themeLight: "Light",
    themeDark: "Dark",
    retry: "Retry",
    close: "Close",
    save: "Save",
    cancel: "Cancel",
    loading: "Loading data...",
    emptyTitle: "No records yet",
    emptyDescription: "Connect the backend service or register your first record to see live information here.",
    errorTitle: "Unable to load data",
    requestIdLabel: "Request ID",
    skipToContent: "Skip to main content",
    menu: "Menu",
    viewAll: "View all"
  },
  states: {
    simulatedBannerTitle: "SIMULATED DEMO DATA",
    simulatedBannerBody: "Displayed records are synthetic Phase 1 preview fixtures (is_simulated = true) — not real farm reports or global statistics.",
    simulatedBadge: "SIMULATED",
    offlineBannerTitle: "Offline — cached data",
    offlineBannerBody: "Showing data last updated {{timestamp}}. Live weather and satellite layers require connectivity.",
    ndviDisclaimerTitle: "Scientific Notice",
    ndviDisclaimerBody: "Vegetation anomalies (NDVI/EVI/NDWI) indicate non-specific crop stress and never independently confirm crop disease.",
    notTrainedTitle: "Model status: NOT_TRAINED",
    notTrainedBody: "No validated CropVision model is registered for this crop yet. Predictions are disabled until independent evaluation passes.",
    modelUnavailableTitle: "Model status: MODEL_UNAVAILABLE",
    modelUnavailableBody: "The inference service is temporarily unreachable. You can save the photo for later or request agronomist review.",
    uncertainTitle: "Uncertain result — human review required",
    uncertainBody: "Confidence is below the validated safety threshold or the image appears out of distribution. Do not treat this as a confirmed diagnosis.",
    predictedTitle: "AI screening output (not confirmed)",
    predictedBody: "Model {{version}} produced a screening signal ({{confidence}}%). Confirm with a qualified agronomist before taking action.",
    askAgronomist: "Request agronomist review"
  },
  crops: {
    maize: "Maize",
    rice: "Rice",
    sorghum: "Sorghum"
  },
  nav: {
    home: "Home",
    farms: "Farms",
    scan: "Scan",
    advisor: "Advisor",
    more: "More",
    overview: "Overview",
    surveillance: "Surveillance",
    monitoring: "Monitoring",
    reports: "Reports",
    commandConsole: "Command Map",
    models: "Model Registry",
    datasets: "Datasets",
    evaluation: "Evaluation"
  },
  sync: {
    synced: "Synced",
    pendingUpload: "Pending upload",
    syncFailed: "Sync failed",
    offlineCached: "Offline cached"
  },
  preview: {
    demoMode: "Demo Preview (SIMULATED)",
    baselineEmpty: "Empty Baseline",
    loadingState: "Loading State",
    errorState: "Error State",
    offlineToggle: "Simulate Offline"
  },
  discover: {
    navHowItWorks: "How it works",
    navWorkspaces: "Workspaces",
    navScience: "Science",
    navDemoCta: "View demo",
    kicker: "Agricultural intelligence",
    headlineLine1: "From a leaf",
    headlineLine2: "to a landscape.",
    subtitle: "Follow crop observations from the field to expert review and regional food security maps.",
    primaryCta: "Explore the demo",
    secondaryCta: "See workspaces",
    ribbonLink: "Follow a field report",
    ribbonBadge: "Illustrative preview · Synthetic data",
    syntheticLabel: "Synthetic data",
    safetyStatement: "CropVision is untrained. This demonstration does not diagnose crop disease.",
    stageField: "Field",
    stageReview: "Review",
    stageRegion: "Region",
    back: "Back",
    next: "Next",
    reset: "Reset",
    openFarmerWorkspace: "Open Farmer workspace"
  }
};
