import type { TranslationDictionary } from "../types";

export const ig: TranslationDictionary = {
  brand: {
    name: "GEOBAL INTELLIGENCE",
    tagline: "Amamihe maka Ugbo Ọ bụla. Nchedo maka Owuwe Ihe Ubi Ọ bụla.",
    farmerApp: "GEOBAL ỌRỤ UGBO",
    operationsApp: "GEOBAL ỌRỤ",
    commandApp: "GEOBAL NDUZI",
    researchApp: "GEOBAL NYOCHA"
  },
  common: {
    language: "Asụsụ",
    themeLight: "Ìhè",
    themeDark: "Ọchịchịrị",
    retry: "Nwaa ọzọ",
    close: "Mechie",
    save: "Chekwaa",
    cancel: "Kagbuo",
    loading: "Na-ebudata data...",
    emptyTitle: "Enweghị ndekọ ugbu a",
    emptyDescription: "Jikọọ ọrụ azụ ma ọ bụ debanye ugbo mbụ gị iji hụ ozi ebe a.",
    errorTitle: "Enweghị ike ibudata data",
    requestIdLabel: "Nọmba Arịrịọ",
    skipToContent: "Mafee gaa na isi ọdịnaya",
    menu: "Menu",
    viewAll: "Hụ niile"
  },
  states: {
    simulatedBannerTitle: "DATA NNWALE (SIMULATED)",
    simulatedBannerBody: "Ndekọ ndị a bụ data nnwale maka nlere anya naanị — ha abụghị akụkọ ugbo n'ezie.",
    simulatedBadge: "NNWALE",
    offlineBannerTitle: "Enweghị ịntanetị — data echekwara",
    offlineBannerBody: "Na-egosi data emelitere ikpeazụ na {{timestamp}}. Ihu igwe na satịlaịtị chọrọ ịntanetị.",
    ndviDisclaimerTitle: "Ọkwa Sayensị",
    ndviDisclaimerBody: "Mgbanwe ahịhịa (NDVI/EVI/NDWI) na-egosi nchekasị osisi nkịtị ma enweghị ike ikwenye ọrịa osisi naanị ya.",
    notTrainedTitle: "Ọnọdụ modulu: NOT_TRAINED",
    notTrainedBody: "A zụbeghị modulu CropVision maka ihe ọkụkụ a. E gbanyụrụ amụma ruo mgbe nyocha kwụụrụ onwe ya gwụrụ.",
    modelUnavailableTitle: "Ọnọdụ modulu: MODEL_UNAVAILABLE",
    modelUnavailableBody: "Ọrụ AI adịghị ugbu a. Ị nwere ike ichekwa foto ahụ ma ọ bụ rịọ nyocha ọkachamara.",
    uncertainTitle: "Nsonaazụ edoghị anya — chọrọ ọkachamara",
    uncertainBody: "Ntụkwasị obi dị ala ma ọ bụ foto edoghị anya. Ewerekwala nke a dị ka nchọpụta ọrịa kwadoro.",
    predictedTitle: "Nsonaazụ nyocha AI (ekwenyebeghị)",
    predictedBody: "Modulu {{version}} gosipụtara ihe nyocha ({{confidence}}%). Kpọtụrụ ọkachamara tupu ime ihe.",
    askAgronomist: "Rịọ nyocha ọkachamara"
  },
  crops: {
    maize: "Ọka",
    rice: "Osikapa",
    sorghum: "Ọka sọrgọm"
  },
  nav: {
    home: "Ụlọ",
    farms: "Ugbo",
    scan: "Nyochaa",
    advisor: "Onye Ndụmọdụ",
    more: "Ọzọ",
    overview: "Nchịkọta",
    surveillance: "Nleba anya",
    monitoring: "Nlekọta",
    reports: "Akụkọ",
    commandConsole: "Map Nduzi",
    models: "Modulu AI",
    datasets: "Nchịkọta Data",
    evaluation: "Nyocha"
  },
  sync: {
    synced: "Ejikọrọ",
    pendingUpload: "Na-eche izipu",
    syncFailed: "Njikọ dara",
    offlineCached: "Echekwara offline"
  },
  preview: {
    demoMode: "Nlere Nnwale (SIMULATED)",
    baselineEmpty: "Ebe Efu",
    loadingState: "Na-ebudata",
    errorState: "Njehie",
    offlineToggle: "Nwalee Offline",
    demoControls: "Njikwa nnwale"
  },
  discover: {
    navPrimaryAria: "Isi menu",
    navMobileAria: "Menu ekwentị",
    navHowItWorks: "Otu o si arụ ọrụ",
    navWorkspaces: "Ebe ọrụ",
    navScience: "Sayensị",
    navDemoCta: "Nyochaa nnwale",
    kicker: "Amamihe ọrụ ugbo",
    headlineLine1: "Site n'otu akwụkwọ",
    headlineLine2: "ruo ala niile.",
    subtitle: "Soro nleba anya ihe ọkụkụ site n'ugbo ruo nyocha ọkachamara na map nchekwa nri mpaghara.",
    primaryCta: "Nyochaa nnwale",
    secondaryCta: "Hụ ebe ọrụ",
    globeAlt: "Ihe osise nnwale nke ubi ebe akwụkwọ ọka gbara ya gburugburu",
    ribbonLink: "Soro akụkọ ugbo",
    ribbonBadge: "Ihe atụ nnwale · Nlere anya",
    syntheticLabel: "Ihe atụ nnwale",
    safetyStatement: "A zụbeghị CropVision. Nnwale a anaghị achọpụta ọrịa ihe ọkụkụ.",
    storyKicker: "Akụkọ mmekọrịta",
    storyTitle: "Otu nleba anya. Echiche atọ.",
    storyIntro: "Soro otu akụkọ ọka nnwale site na nchekwa offline ruo nyocha ọkachamara na nchịkọta mpaghara. Enweghị oku netwọk ebe a.",
    caseBadge: "Ihe atụ SYN-MZ-014 · Ugbo ọka nnwale",
    whatChangesLabel: "Ihe na-agbanwe ebe a",
    stageGroupAria: "Ọkwa nleba anya nnwale",
    stageField: "Ugbo",
    stageReview: "Nyocha",
    stageRegion: "Mpaghara",
    back: "Azụ",
    next: "Ọzọ",
    reset: "Malitegharịa",
    stages: {
      field: {
        eyebrow: "01 · Nleba anya ugbo · Data nnwale",
        heading: "Echekwara na ngwaọrụ",
        body: "Onye ọrụ ugbo dekọrọ ahịrị ọcha n'akwụkwọ ọka nnwale (SYN-MZ-014). Ndekọ ahụ nọ na ngwaọrụ n'enweghị izipu, GPS n'ezie ma ọ bụ ndụmọdụ ọgwụ.",
        whatChanges: "Na-emepụta ndekọ n'ekwentị ma belata nha foto tupu izipu.",
        meta: "Ọnọdụ: Ndekọ ngwaọrụ naanị · Enweghị netwọk",
        caption: "Ihe osise ugbo nnwale",
        svgAria: "Ihe osise ugbo ọka nnwale nwere otu akara ndekọ"
      },
      review: {
        eyebrow: "02 · Nyocha ọkachamara · Data nnwale",
        heading: "Na-eche mkpebi mmadụ",
        body: "Mgbe njikọ nnwale gasịrị, SYN-MZ-014 abanye n'ahịrị nyocha ọkachamara ya na ihe odide ugbo na mma foto. A maghị ihe kpatara ya.",
        whatChanges: "Na-ebufe otu ndekọ ọka ahụ gaa n'ahịrị ọkachamara n'ekwupụtaghị ọrịa.",
        meta: "Ọnọdụ nyocha: POSSIBLE_SYMPTOM · Chọrọ ọkachamara",
        caption: "Fayịl nyocha nnwale (ekwenyebeghị)",
        svgAria: "Ihe osise ndekọ nyocha nke a na-amaghị ihe kpatara ya"
      },
      region: {
        eyebrow: "03 · Nchịkọta mpaghara · Data nnwale",
        heading: "Ụdị kwesịrị nyocha",
        body: "E jikọtara SYN-MZ-014 na akụkọ e zoro aha (k ≥ 10 ugbo) iji gosi ebe ndị otu nwere ike ịga lelee. Ìgwè naanị ya anaghị ekwenye ọrịa.",
        whatChanges: "Na-ewepụ aha ugbo na ebe kpọmkwem, na-egosi naanị ọnụ ọgụgụ k ≥ 10.",
        meta: "Nchịkọta: Selụ nnukwu · E zoro ugbo ọ bụla",
        caption: "Nchịkọta nnwale (ọ bụghị akaebe satịlaịtị)",
        svgAria: "Map mpaghara nnwale nwere nchedo nzuzo"
      }
    },
    workspacesKicker: "Ebe ọrụ ikpo okwu",
    workspacesTitleLead: "Otu echiche banyere ",
    workspacesTitleAccent: "ahụike ihe ọkụkụ.",
    workspacesTablistAria: "Ebe ọrụ GEOBAL",
    standaloneNote: "Ebe ọrụ dị iche na ngalaba GEOBAL (nnwale naanị; a nyebeghị ikike pilot).",
    openFarmerWorkspace: "Mepee ebe Ọrụ Ugbo",
    workspaces: {
      farmer: {
        label: "Ọrụ Ugbo",
        audience: "Ndị ọrụ ugbo nta na nnukwu",
        description: "Ngwa ekwentị otu aka maka ìhè anwụ na ịntanetị adịghị ike: were foto, lelee izipu, gụọ ndụmọdụ.",
        h1: "Ahịrị nchekwa maka akaụntụ ọ bụla",
        h2: "Mbelata nha foto na ngwaọrụ",
        h3: "Ọnụ ụzọ NOT_TRAINED kwụ ọtọ",
        statusLabel: "Nnwale · Na-arụ ọrụ offline"
      },
      operations: {
        label: "Ọrụ",
        audience: "Ọkachamara ọrụ ugbo na ndị nnyemaaka",
        description: "Ebe nyocha ahaziri nke na-ejikọ nkọwa ugbo na bọtịnụ nkwado nwere nyocha ikike.",
        h1: "Ahịrị nyocha a haziri ahazi",
        h2: "Ọdịiche n'etiti Kwenye na akụkọ ochie",
        h3: "Nchekwa mkpebi nwere ikike",
        statusLabel: "Nnwale · Pilot kwụsịrị"
      },
      command: {
        label: "Nduzi",
        audience: "Ndị nchekwa nri na ụlọ ọrụ",
        description: "Map mpaghara na-egosi naanị selụ e zoro nzuzo ya na akụkọ agba na tebụl data.",
        h1: "Nzuzo k ≥ 10 ugbo",
        h2: "Nkewa n'etiti ezigbo data na nnwale",
        h3: "Map na tebụl nwere keyboard",
        statusLabel: "Nnwale · Map dị ndụ agbanyụrụ"
      },
      research: {
        label: "Nyocha",
        audience: "Ndị sayensị ọrụ ugbo na AI",
        description: "Ebe nchịkwa maka ikikere data, nkewa na-egbochi ntapu na ọnọdụ nyocha modulu.",
        h1: "Ntọala NOT_TRAINED na-adịgide",
        h2: "Enweghị ọnụ ọgụgụ ụgha",
        h3: "Nyocha mpụga kwụụrụ onwe ya",
        statusLabel: "Ntọala · A zụbeghị modulu"
      }
    },
    enginesKicker: "Injini amamihe asatọ",
    enginesTitle: "Ọnọdụ eziokwu maka ngalaba ọ bụla.",
    groupCapture: "Foto na nchọpụta",
    groupEnvironment: "Gburugburu na ihe ize ndụ",
    groupGuidance: "Ndụmọdụ na mpaghara",
    engines: {
      cropVision: { status: "NOT_TRAINED", note: "Ntọala nyocha echedoro; a zụbeghị modulu ọ bụla." },
      plantHealth: { status: "Chọrọ nkwado sayensị", note: "Na-ekewa mgbaàmà a na-ekwenyebeghị site na nyocha ọkachamara." },
      agroClimate: { status: "Chọrọ onye na-eweta mpụga", note: "Ihu igwe na-egosi oge data ochie." },
      geoAgro: { status: "Chọrọ onye na-eweta mpụga", note: "Ihe ngosi ahịhịa; ọ bụghị akaebe ọrịa naanị ya." },
      pestRisk: { status: "Iwu naanị", note: "Atụmatụ ihe ize ndụ na-eche nhazi NARS." },
      cropGrowth: { status: "Iwu naanị", note: "Usoro uto na kalenda ọkụkụ nnwale." },
      agroAdvisor: { status: "Chọrọ nkwado ọkachamara", note: "Ọbá akwụkwọ asụsụ 5 offline nwere nchedo ọgwụ." },
      foodSecurity: { status: "Iwu naanị", note: "Ihe ngosi mpaghara nwere iwu nzuzo k ≥ 10." }
    },
    scienceKicker: "Sayensị na ntụkwasị obi",
    scienceTitle: "Ebe ikpe mmadụ dị mkpa.",
    scienceBody: "Mgbaàmà ma ọ bụ mgbanwe ahịhịa nwere ike inwe ọtụtụ ihe kpatara ya. Ihe atụ a na-egosi otu akaebe si eru ọkachamara n'enweghị nchọpụta akpaka.",
    coverBannerAlt: "Ọkọlọtọ GEOBAL INTELLIGENCE n'elu ahịrị ugbo",
    footerNote: "Nlere tupu ntọhapụ (0.1.0-alpha.1). CropVision NOT_TRAINED · Pilot kwụsịrị · E tinyebeghị ya.",
    backToTop: "Laghachi n'elu",
    svgReviewTag: "IHE ATỤ · SYN-MZ-014",
    svgReviewHeadline: "Ahịrị ọcha n'akwụkwọ",
    svgReviewModel: "Ọnọdụ modulu: NOT_TRAINED",
    svgReviewCause: "Ihe kpatara ya: A maghị — chọrọ nyocha",
    svgReviewActionsHeading: "Nhọrọ ọkachamara na Ọrụ (ihe atụ naanị, ọ bụghị bọtịnụ)",
    svgReviewConfirm: "Kwenye",
    svgReviewMorePhotos: "Foto ọzọ",
    svgReviewReject: "Jụ",
    svgRegionCaption: "Nchịkọta nnwale (k ≥ 10) · Ìgwè anaghị ekwenye ọrịa",
    svgRegionCheck: "Lelee (n=31)"
  },
  operations: {
    orgScopeNote: "Ọkwa gị na-ekpebi ihe ị nwere ike ịnweta na nzukọ a.",
    signInTitle: "Nbanye Ọrụ",
    signInDescription: "Banye na akaụntụ Ọrụ nwere ikike iji budata ahịrị nyocha. Mgbe ị pụrụ apụ, a na-egosi data nnwale.",
    modeDemo: "Nnwale",
    modeEmpty: "Efu",
    modeLoading: "Na-ebudata",
    modeError: "Njehie"
  },
  research: {
    licensePending: "Nyocha na nkwado ikikere na-eche",
    licenseNotCollected: "A chịkọtaghị ya ugbu a",
    licenseApproved: "Enyochala ma kwado ya",
    licenseUnknown: "A mataghị ọnọdụ ikikere — egbochiri ya"
  },
  command: {
    narrowCellsHeading: "Selụ mpaghara (pịa ka ị lee)",
    narrowCellsAria: "Ndepụta selụ mpaghara nwere akara"
  }
};
