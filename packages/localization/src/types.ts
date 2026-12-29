import type { SupportedLocale } from "@geobal/shared-types";

export interface DiscoverStageCopy {
  eyebrow: string;
  heading: string;
  body: string;
  whatChanges: string;
  meta: string;
  caption: string;
  svgAria: string;
}

export interface DiscoverWorkspaceCopy {
  label: string;
  audience: string;
  description: string;
  h1: string;
  h2: string;
  h3: string;
  statusLabel: string;
}

export interface DiscoverEngineCopy {
  status: string;
  note: string;
}

export interface TranslationDictionary {
  brand: {
    name: string;
    tagline: string;
    farmerApp: string;
    operationsApp: string;
    commandApp: string;
    researchApp: string;
  };
  common: {
    language: string;
    themeLight: string;
    themeDark: string;
    retry: string;
    close: string;
    save: string;
    cancel: string;
    loading: string;
    emptyTitle: string;
    emptyDescription: string;
    errorTitle: string;
    requestIdLabel: string;
    skipToContent: string;
    menu: string;
    viewAll: string;
  };
  states: {
    simulatedBannerTitle: string;
    simulatedBannerBody: string;
    simulatedBadge: string;
    offlineBannerTitle: string;
    offlineBannerBody: string;
    ndviDisclaimerTitle: string;
    ndviDisclaimerBody: string;
    notTrainedTitle: string;
    notTrainedBody: string;
    modelUnavailableTitle: string;
    modelUnavailableBody: string;
    uncertainTitle: string;
    uncertainBody: string;
    predictedTitle: string;
    predictedBody: string;
    askAgronomist: string;
  };
  crops: {
    maize: string;
    rice: string;
    sorghum: string;
  };
  nav: {
    home: string;
    farms: string;
    scan: string;
    advisor: string;
    more: string;
    overview: string;
    surveillance: string;
    monitoring: string;
    reports: string;
    commandConsole: string;
    models: string;
    datasets: string;
    evaluation: string;
  };
  sync: {
    synced: string;
    pendingUpload: string;
    syncFailed: string;
    offlineCached: string;
  };
  preview: {
    demoMode: string;
    baselineEmpty: string;
    loadingState: string;
    errorState: string;
    offlineToggle: string;
    demoControls: string;
  };
  discover: {
    navPrimaryAria: string;
    navMobileAria: string;
    footerNavAria: string;
    navHowItWorks: string;
    navWorkspaces: string;
    navEngines: string;
    navScience: string;
    navPrivacy: string;
    navDemoCta: string;
    kicker: string;
    headlineLine1: string;
    headlineLine2: string;
    subtitle: string;
    primaryCta: string;
    secondaryCta: string;
    globeAlt: string;
    ribbonLink: string;
    ribbonBadge: string;
    syntheticLabel: string;
    safetyStatement: string;
    storyKicker: string;
    storyTitle: string;
    storyIntro: string;
    caseBadge: string;
    whatChangesLabel: string;
    stageGroupAria: string;
    stageField: string;
    stageReview: string;
    stageRegion: string;
    back: string;
    next: string;
    reset: string;
    stages: {
      field: DiscoverStageCopy;
      review: DiscoverStageCopy;
      region: DiscoverStageCopy;
    };
    workspacesKicker: string;
    workspacesTitleLead: string;
    workspacesTitleAccent: string;
    workspacesTablistAria: string;
    standaloneNote: string;
    openFarmerWorkspace: string;
    workspaces: {
      farmer: DiscoverWorkspaceCopy;
      operations: DiscoverWorkspaceCopy;
      command: DiscoverWorkspaceCopy;
      research: DiscoverWorkspaceCopy;
    };
    enginesKicker: string;
    enginesTitle: string;
    groupCapture: string;
    groupEnvironment: string;
    groupGuidance: string;
    engines: {
      cropVision: DiscoverEngineCopy;
      plantHealth: DiscoverEngineCopy;
      agroClimate: DiscoverEngineCopy;
      geoAgro: DiscoverEngineCopy;
      pestRisk: DiscoverEngineCopy;
      cropGrowth: DiscoverEngineCopy;
      agroAdvisor: DiscoverEngineCopy;
      foodSecurity: DiscoverEngineCopy;
    };
    scienceKicker: string;
    scienceTitle: string;
    scienceBody: string;
    coverBannerAlt: string;
    footerNote: string;
    backToTop: string;
    svgReviewTag: string;
    svgReviewHeadline: string;
    svgReviewModel: string;
    svgReviewCause: string;
    svgReviewActionsHeading: string;
    svgReviewConfirm: string;
    svgReviewMorePhotos: string;
    svgReviewReject: string;
    svgRegionCaption: string;
    svgRegionCheck: string;
    notFoundEyebrow: string;
    notFoundTitle: string;
    notFoundBody: string;
    notFoundHomeCta: string;
    previewBadge: string;
    previewFarmerLine1: string;
    previewFarmerLine2: string;
    previewOperationsLine1: string;
    previewOperationsLine2: string;
    previewOperationsStatus: string;
    reviewCardAria: string;
    privacyKicker: string;
    privacyTitle: string;
    privacyBody: string;
    privacyP1: string;
    privacyP2: string;
    privacyP3: string;
    privacyP4: string;
    privacyHostNote: string;
    previewCommandSvgAria: string;
    previewCommandCaption: string;
    previewCommandZero: string;
    previewCommandMissing: string;
    previewCommandCloud: string;
    previewCommandSuppressed: string;
    previewResearchLine1: string;
    previewResearchLine2: string;
  };
  provenance: {
    observed: string;
    modelEstimate: string;
    forecast: string;
    simulated: string;
  };
  charts: {
    ndviAriaLabel: string;
    ndviEmpty: string;
    ndviValidScl: string;
    ndviCloudMasked: string;
    severityAriaLabel: string;
    severityEmpty: string;
    severityLow: string;
    severityModerate: string;
    severityHigh: string;
  };
  operations: {
    orgScopeNote: string;
    signInTitle: string;
    signInDescription: string;
    feedsInactive: string;
    statusActualData: string;
    statusLoading: string;
    statusNoRecords: string;
    statusUnauthorized: string;
    statusUnavailable: string;
    statusSignedOut: string;
    statusPreviewOnly: string;
    emailLabel: string;
    passwordLabel: string;
    signInButton: string;
    loadingButton: string;
    signedInAs: string;
    signOutButton: string;
    sessionExpiredError: string;
    unauthorizedQueueError: string;
    apiUnavailableError: string;
    authFailedError: string;
    previewErrorMessage: string;
    noPendingTitle: string;
    noPendingDescription: string;
    metricRegisteredFields: string;
    metricPendingReviews: string;
    metricCropVisionStatus: string;
    metricCloudMaskedScenes: string;
    seeFarmsTab: string;
    sampleDataPreview: string;
    honestBaseline: string;
    satelliteFeedInactiveSample: string;
    ndviChartTitle: string;
    ndviChartSubtitle: string;
    severityChartTitle: string;
    severityChartSubtitle: string;
    recentQueueTitle: string;
    openWorkbench: string;
    defaultField: string;
    defaultFarm: string;
    modeDemo: string;
    modeEmpty: string;
    modeLoading: string;
    modeError: string;
  };
  research: {
    accessScopeNote: string;
    licensePending: string;
    licenseNotCollected: string;
    licenseApproved: string;
    licenseUnknown: string;
  };
  command: {
    narrowCellsHeading: string;
    narrowCellsAria: string;
  };
}

export const LOCALE_LABELS: Record<SupportedLocale, string> = {
  en: "English",
  ha: "Hausa",
  yo: "Yorùbá",
  ig: "Igbo",
  fr: "Français"
};
