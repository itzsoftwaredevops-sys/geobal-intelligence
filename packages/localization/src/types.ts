import type { SupportedLocale } from "@geobal/shared-types";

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
  };
  discover: {
    navHowItWorks: string;
    navWorkspaces: string;
    navScience: string;
    navDemoCta: string;
    kicker: string;
    headlineLine1: string;
    headlineLine2: string;
    subtitle: string;
    primaryCta: string;
    secondaryCta: string;
    ribbonLink: string;
    ribbonBadge: string;
    syntheticLabel: string;
    safetyStatement: string;
    stageField: string;
    stageReview: string;
    stageRegion: string;
    back: string;
    next: string;
    reset: string;
    openFarmerWorkspace: string;
  };
}

export const LOCALE_LABELS: Record<SupportedLocale, string> = {
  en: "English",
  ha: "Hausa",
  yo: "Yorùbá",
  ig: "Igbo",
  fr: "Français"
};
