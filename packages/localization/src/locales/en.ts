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
    simulatedBannerBody: "Displayed records are sample data for preview only — not real farm reports or global statistics.",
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
    offlineToggle: "Simulate Offline",
    demoControls: "Demo controls"
  },
  discover: {
    navPrimaryAria: "Primary",
    navMobileAria: "Mobile",
    navHowItWorks: "How it works",
    navWorkspaces: "Workspaces",
    navScience: "Science",
    navDemoCta: "Explore demo",
    kicker: "Agricultural intelligence",
    headlineLine1: "From a leaf",
    headlineLine2: "to a landscape.",
    subtitle: "Follow crop observations from the field to expert review and regional food security maps.",
    primaryCta: "Explore demo",
    secondaryCta: "See workspaces",
    globeAlt: "Sculptural illustration of cultivated agricultural fields wrapped in a maize leaf",
    ribbonLink: "Follow a field report",
    ribbonBadge: "Synthetic example · Illustrative preview",
    syntheticLabel: "Synthetic example",
    safetyStatement: "CropVision is untrained. This demonstration does not diagnose crop disease.",
    storyKicker: "Interactive story",
    storyTitle: "One observation. Three views.",
    storyIntro: "Step through one fictional maize report from offline capture to expert review and coarse regional aggregation. No network request or queue write occurs here.",
    caseBadge: "Case SYN-MZ-014 · Fictional maize plot",
    whatChangesLabel: "What changes here",
    stageGroupAria: "Synthetic observation stage",
    stageField: "Field",
    stageReview: "Review",
    stageRegion: "Region",
    back: "Back",
    next: "Next",
    reset: "Reset",
    stages: {
      field: {
        eyebrow: "01 · Field observation · Sample data",
        heading: "Saved locally on device",
        body: "A grower records pale streaks on a fictional maize leaf (Case SYN-MZ-014). The observation stays queued locally with no upload, real GPS coordinate, or treatment advice.",
        whatChanges: "Creates a local draft on the grower's device with photo compression before sync.",
        meta: "Queue state: Local draft only · No network call",
        caption: "Illustrative field plot grid (fictional layout)",
        svgAria: "Illustrative fictional maize field grid showing a single local draft marker"
      },
      review: {
        eyebrow: "02 · Expert review · Sample data",
        heading: "Awaiting human adjudication",
        body: "After simulated sync, Case SYN-MZ-014 enters an agronomist review queue with field notes and image-quality context. Its cause remains unknown pending qualified review.",
        whatChanges: "Moves the same maize record into an authorized reviewer queue without declaring a disease.",
        meta: "Assessment status: POSSIBLE_SYMPTOM · Human review required",
        caption: "Illustrative review record dossier (not confirmed)",
        svgAria: "Illustrative observation review record showing unknown cause awaiting agronomist"
      },
      region: {
        eyebrow: "03 · Regional summary · Sample data",
        heading: "A pattern worth checking",
        body: "Case SYN-MZ-014 is grouped with anonymized reports (k ≥ 10 distinct farms) to highlight areas for field inspection. A cluster alone never confirms crop disease.",
        whatChanges: "Removes farm identity and coordinates, displaying only coarse k ≥ 10 counts.",
        meta: "Aggregation: Coarse cell · Individual farms suppressed",
        caption: "Illustrative spatial aggregate (not satellite evidence)",
        svgAria: "Illustrative coarse aggregated regional grid showing privacy-suppressed cluster"
      }
    },
    workspacesKicker: "Platform workspaces",
    workspacesTitleLead: "A shared view of ",
    workspacesTitleAccent: "crop health.",
    workspacesTablistAria: "GEOBAL workspaces",
    standaloneNote: "Separate workspace in the GEOBAL suite (sample preview; field pilot not yet authorized).",
    openFarmerWorkspace: "Open Farmer workspace",
    workspaces: {
      farmer: {
        label: "Farmer",
        audience: "Smallholder & commercial growers",
        description: "One-handed mobile app designed for bright sunlight and weak connectivity: capture crop photos, inspect pending sync, and browse offline guidance.",
        h1: "Offline device queue saved per account",
        h2: "Local photo resizing & metadata removal",
        h3: "Honest NOT_TRAINED screening gate",
        statusLabel: "Synthetic preview · Offline-capable"
      },
      operations: {
        label: "Operations",
        audience: "Agronomists, extension officers & co-ops",
        description: "Structured triage workbench pairing observation details, crop context, and explicit confirmation controls with role-based authorization checks.",
        h1: "Filtered list-and-detail review queue",
        h2: "Exact Confirm vs historical review distinction",
        h3: "Role-checked audit review persistence",
        statusLabel: "Synthetic preview · Pilot blocked"
      },
      command: {
        label: "Command",
        audience: "Food-security teams & institutions",
        description: "Map-first regional intelligence console exposing only aggregated, privacy-suppressed cells alongside legends, provenance, and accessible data tables.",
        h1: "k ≥ 10 farm anonymity suppression",
        h2: "Observed / estimated / simulated separation",
        h3: "Keyboard-accessible map & table toggle",
        statusLabel: "Synthetic preview · Live tiles inactive"
      },
      research: {
        label: "Research",
        audience: "Agricultural & ML scientists",
        description: "Disciplined governance workspace for dataset licensing, anti-leakage split contracts, evaluation prerequisites, and model promotion gates.",
        h1: "Persistent NOT_TRAINED baseline",
        h2: "Zero fabricated accuracy or curves",
        h3: "Independent external evaluation gate",
        statusLabel: "Scaffold · No models trained"
      }
    },
    enginesKicker: "Eight intelligence engines",
    enginesTitle: "Honest status for every module.",
    groupCapture: "Capture & diagnosis",
    groupEnvironment: "Environment & risk",
    groupGuidance: "Guidance & regional view",
    engines: {
      cropVision: { status: "NOT_TRAINED", note: "Authenticated, isolated inference scaffold; zero production models trained." },
      plantHealth: { status: "Needs scientific validation", note: "Separates unconfirmed symptoms from expert-reviewed records." },
      agroClimate: { status: "External provider required", note: "Weather adapter with explicit staleness and outage handling." },
      geoAgro: { status: "External provider required", note: "Cloud-masked vegetation indices; never standalone disease confirmation." },
      pestRisk: { status: "Heuristic only", note: "Rule-based environmental risk scoring pending NARS calibration." },
      cropGrowth: { status: "Heuristic only", note: "Growth-stage timelines and anomaly flags with draft crop calendars." },
      agroAdvisor: { status: "Needs expert validation", note: "Offline 5-locale library with strict pesticide-safety guardrails." },
      foodSecurity: { status: "Heuristic only", note: "Composite regional indicators enforcing k ≥ 10 anonymity." }
    },
    scienceKicker: "Science & trust",
    scienceTitle: "Where human judgment matters.",
    scienceBody: "A symptom or a change in vegetation index can have multiple causes. This preview illustrates how evidence reaches a qualified reviewer without automated diagnoses or unverified treatment dosages.",
    coverBannerAlt: "GEOBAL INTELLIGENCE brand banner over subtle agricultural contour lines",
    footerNote: "Pre-release preview (0.1.0-alpha.1). CropVision is NOT_TRAINED · Field pilot paused · Not deployed.",
    backToTop: "Back to top",
    svgReviewTag: "SYNTHETIC CASE · SYN-MZ-014",
    svgReviewHeadline: "Pale leaf streaks",
    svgReviewModel: "Model status: NOT_TRAINED",
    svgReviewCause: "Cause: Unknown — review needed",
    svgReviewActionsHeading: "Reviewer options in Operations (illustrative, non-interactive)",
    svgReviewConfirm: "Confirm",
    svgReviewMorePhotos: "More photos",
    svgReviewReject: "Reject",
    svgRegionCaption: "Coarse illustrative grid (k ≥ 10) · Cluster alone cannot confirm disease",
    svgRegionCheck: "Check (n=31)"
  },
  operations: {
    orgScopeNote: "Your role determines what you can access in this organization.",
    signInTitle: "Operations sign-in",
    signInDescription: "Sign in with an authorized operations account to load your live review queue. Signed-out views show synthetic preview data.",
    modeDemo: "Demo",
    modeEmpty: "Empty",
    modeLoading: "Loading",
    modeError: "Error"
  },
  research: {
    licensePending: "License verification and approval pending",
    licenseNotCollected: "Not yet collected",
    licenseApproved: "Verified and approved",
    licenseUnknown: "License status unverified — restricted"
  },
  command: {
    narrowCellsHeading: "Regional cells (tap to inspect)",
    narrowCellsAria: "Keyed regional cells list"
  }
};
