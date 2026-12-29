import type { SupportedLocale } from "@geobal/shared-types";

export interface PublicDiscoverStageCopy {
  eyebrow: string;
  heading: string;
  body: string;
  whatChanges: string;
  meta: string;
  caption: string;
  svgAria: string;
}

export interface PublicDiscoverWorkspaceCopy {
  label: string;
  audience: string;
  description: string;
  h1: string;
  h2: string;
  h3: string;
  statusLabel: string;
}

export interface PublicDiscoverEngineCopy {
  status: string;
  note: string;
}

/**
 * Strictly presentation-only dictionary for the public static demonstration.
 * Must NEVER contain operational API paths, auth messages, RBAC hints,
 * internal schema names, or backend error copy.
 */
export interface PublicTranslationDictionary {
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
    skipToContent: string;
    menu: string;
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
      field: PublicDiscoverStageCopy;
      review: PublicDiscoverStageCopy;
      region: PublicDiscoverStageCopy;
    };
    workspacesKicker: string;
    workspacesTitleLead: string;
    workspacesTitleAccent: string;
    workspacesTablistAria: string;
    standaloneNote: string;
    openFarmerWorkspace: string;
    workspaces: {
      farmer: PublicDiscoverWorkspaceCopy;
      operations: PublicDiscoverWorkspaceCopy;
      command: PublicDiscoverWorkspaceCopy;
      research: PublicDiscoverWorkspaceCopy;
    };
    enginesKicker: string;
    enginesTitle: string;
    groupCapture: string;
    groupEnvironment: string;
    groupGuidance: string;
    engines: {
      cropVision: PublicDiscoverEngineCopy;
      plantHealth: PublicDiscoverEngineCopy;
      agroClimate: PublicDiscoverEngineCopy;
      geoAgro: PublicDiscoverEngineCopy;
      pestRisk: PublicDiscoverEngineCopy;
      cropGrowth: PublicDiscoverEngineCopy;
      agroAdvisor: PublicDiscoverEngineCopy;
      foodSecurity: PublicDiscoverEngineCopy;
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
}

export const PUBLIC_LOCALE_LABELS: Record<SupportedLocale, string> = {
  en: "English",
  ha: "Hausa",
  yo: "Yorùbá",
  ig: "Igbo",
  fr: "Français"
};
