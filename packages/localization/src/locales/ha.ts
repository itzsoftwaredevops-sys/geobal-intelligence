import type { TranslationDictionary } from "../types";

export const ha: TranslationDictionary = {
  brand: {
    name: "GEOBAL INTELLIGENCE",
    tagline: "Basira ga Kowane Gona. Tsaro ga Kowane Girbi.",
    farmerApp: "GEOBAL MANOMA",
    operationsApp: "GEOBAL AIYUKA",
    commandApp: "GEOBAL JAGORA",
    researchApp: "GEOBAL BINCIKE"
  },
  common: {
    language: "Harshe",
    themeLight: "Haske",
    themeDark: "Duhu",
    retry: "Sake gwadawa",
    close: "Rufe",
    save: "Ajiye",
    cancel: "Soke",
    loading: "Ana loda bayanai...",
    emptyTitle: "Babu bayanai tukuna",
    emptyDescription: "Hada sabis na baya ko yi rajistar gonarku ta farko domin ganin bayanai a nan.",
    errorTitle: "An kasa loda bayanai",
    requestIdLabel: "Lambar Buƙata",
    skipToContent: "Tsallake zuwa babban abun ciki",
    menu: "Menu",
    viewAll: "Duba duka"
  },
  states: {
    simulatedBannerTitle: "BAYANAN GWĀJI NE",
    simulatedBannerBody: "Waɗannan bayanai misalin gwāji ne kawai — ba rahotannin gonaki na gaske ba ne.",
    simulatedBadge: "GWĀJI",
    offlineBannerTitle: "Babu intanet — bayanan da aka adana",
    offlineBannerBody: "Ana nuna bayanan da aka sabunta a {{timestamp}}. Sabon yanayi da tauraron ɗan adam suna buƙatar intanet.",
    ndviDisclaimerTitle: "Sanarwar Kimiyya",
    ndviDisclaimerBody: "Canjin launin shuka (NDVI/EVI/NDWI) yana nuna damuwar shuka ne kawai kuma ba ya tabbatar da cutar amfanin gona shi kaɗai.",
    notTrainedTitle: "Matsayin samfuri: NOT_TRAINED",
    notTrainedBody: "Ba a horar da ingantaccen samfurin CropVision na wannan amfanin gona tukuna ba. Ba a yin hasashe har sai an kammala gwaji.",
    modelUnavailableTitle: "Matsayin samfuri: MODEL_UNAVAILABLE",
    modelUnavailableBody: "Ba a iya samun sabis na AI a yanzu ba. Za ku iya ajiye hoton ko neman taimakon masanin noma.",
    uncertainTitle: "Sakamakon bai tabbata ba — a nemi masani",
    uncertainBody: "Amincewa ta yi ƙasa ko hoton bai fito sarai ba. Kada a ɗauki wannan a matsayin tabbataccen ganewar cuta.",
    predictedTitle: "Sakamakon gwajin AI (ba a tabbatar ba)",
    predictedBody: "Samfurin {{version}} ya bayar da alamar bincike ({{confidence}}%). A tuntuɓi masanin noma kafin ɗaukar mataki.",
    askAgronomist: "Nemi binciken masanin noma"
  },
  crops: {
    maize: "Masara",
    rice: "Shinkafa",
    sorghum: "Dawa"
  },
  nav: {
    home: "Gida",
    farms: "Gonaki",
    scan: "Duba",
    advisor: "Shawara",
    more: "Ƙari",
    overview: "Taƙaice",
    surveillance: "Sa ido",
    monitoring: "Kulawa",
    reports: "Rahotanni",
    commandConsole: "Taswirar Jagora",
    models: "Samfura",
    datasets: "Bayanai",
    evaluation: "Gwaji"
  },
  sync: {
    synced: "An daidaita",
    pendingUpload: "Ana jiran aikawa",
    syncFailed: "Daidaitawa ta gaza",
    offlineCached: "An ajiye ba intanet"
  },
  preview: {
    demoMode: "Gwajin Fuska (SIMULATED)",
    baselineEmpty: "Fanko",
    loadingState: "Ana Lodawa",
    errorState: "Kuskure",
    offlineToggle: "Gwada Ba Intanet",
    demoControls: "Kayan gwaji"
  },
  discover: {
    navPrimaryAria: "Babban menu",
    navMobileAria: "Menu na waya",
    navHowItWorks: "Yadda yake aiki",
    navWorkspaces: "Wuraren aiki",
    navScience: "Kimiyya",
    navDemoCta: "Bincika gwaji",
    kicker: "Basirar aikin gona",
    headlineLine1: "Daga ganye ɗaya",
    headlineLine2: "zuwa fadin ƙasa.",
    subtitle: "Bi rahoton amfanin gona daga filin gona zuwa binciken masani da taswirorin tsaron abinci.",
    primaryCta: "Bincika gwaji",
    secondaryCta: "Duba wuraren aiki",
    globeAlt: "Zanen misali na gonakin amfanin gona kewaye da ganyen masara",
    ribbonLink: "Bi rahoton gona",
    ribbonBadge: "Misali na gwāji · Ganin samfuri",
    syntheticLabel: "Misali na gwāji",
    safetyStatement: "Ba a horar da CropVision ba tukuna. Wannan misali ba ya gano cutar amfanin gona.",
    storyKicker: "Labari mai motsi",
    storyTitle: "Rahoto ɗaya. Ra'ayoyi uku.",
    storyIntro: "Bi rahoton masara na misali daga ɗaukar hoto ba intanet zuwa binciken masani da taƙaitaccen taswirar yanki. Babu kiran hanyar sadarwa ko rubuta layin jira a nan.",
    caseBadge: "Misali SYN-MZ-014 · Gonar masara ta misali",
    whatChangesLabel: "Abin da ke canzawa a nan",
    stageGroupAria: "Matakan misalin lura",
    stageField: "Gona",
    stageReview: "Bincike",
    stageRegion: "Yanki",
    back: "Baya",
    next: "Gaba",
    reset: "Sake saitawa",
    stages: {
      field: {
        eyebrow: "01 · Lura a gona · Misalin gwāji",
        heading: "An adana a kan na'ura",
        body: "Manomi ya rubuta alamun fararen layuka a ganyen masara na misali (SYN-MZ-014). Rahoton ya zauna a kan na'ura ba tare da aikawa, ainihin GPS, ko shawarar magani ba.",
        whatChanges: "Yana ƙirƙirar daftari a kan na'urar manomi tare da rage girman hoto kafin daidaitawa.",
        meta: "Matsayi: Daftarin na'ura kawai · Babu hanyar sadarwa",
        caption: "Zanen gonar masara na misali",
        svgAria: "Zanen filin masara na misali mai alamar daftari ɗaya"
      },
      review: {
        eyebrow: "02 · Binciken masani · Misalin gwāji",
        heading: "Ana jiran hukuncin ɗan adam",
        body: "Bayan daidaitawar gwaji, rahoton SYN-MZ-014 yana shiga jerin binciken masanin noma tare da bayanan gona da ingancin hoto. Ba a san musabbabin ba tukuna.",
        whatChanges: "Yana tura wannan rahoton masara zuwa jerin masani ba tare da tabbatar da cuta ba.",
        meta: "Matsayin bincike: POSSIBLE_SYMPTOM · Ana buƙatar masani",
        caption: "Fayil na binciken misali (ba a tabbatar ba)",
        svgAria: "Zanen bayanan binciken masani mai musabbabin da ba a sani ba"
      },
      region: {
        eyebrow: "03 · Taƙaitaccen yanki · Misalin gwāji",
        heading: "Tsari da ya cancanci dubawa",
        body: "An haɗa rahoton SYN-MZ-014 da wasu rahotanni masu ɓoyayyen suna (k ≥ 10 gonaki) don nuna wuraren dubawa. Tari kaɗai ba ya tabbatar da cuta.",
        whatChanges: "Yana cire sunayen gonaki da wurare, yana nuna adadi kaɗan k ≥ 10 kawai.",
        meta: "Taƙaitawa: Ƙaramin yanki · An ɓoye gonaki ɗaya-ɗaya",
        caption: "Zanen taƙaitaccen yanki (ba hoton tauraron ɗan adam ba)",
        svgAria: "Taswirar yanki ta misali mai ɓoyayyen bayanan gonaki"
      }
    },
    workspacesKicker: "Wuraren aikin dandali",
    workspacesTitleLead: "Ra'ayi guda kan ",
    workspacesTitleAccent: "lafiyar amfanin gona.",
    workspacesTablistAria: "Wuraren aiki na GEOBAL",
    standaloneNote: "Wurin aiki na daban a rukunin GEOBAL (misali ne; ba a ba da izinin gwajin filin gona ba).",
    openFarmerWorkspace: "Buɗe wurin Manoma",
    workspaces: {
      farmer: {
        label: "Manoma",
        audience: "Ƙanana da manyan manoma",
        description: "Manhajar waya ta hannu ɗaya don hasken rana da rashin intanet mai ƙarfi: ɗauki hoton gona, duba layin aikawa, karanta jagora.",
        h1: "Layin jira a na'ura ga kowane asusu",
        h2: "Rage girman hoto da cire bayanan boye",
        h3: "Ƙofar NOT_TRAINED mai gaskiya",
        statusLabel: "Misalin gwāji · Yana aiki ba intanet"
      },
      operations: {
        label: "Aiyuka",
        audience: "Masanan noma da jami'an faɗaɗawa",
        description: "Wurin tantancewa mai tsari da bayanan gona, nau'in amfanin gona da maballin tabbatarwa tare da duba izini.",
        h1: "Jerin bincike da cikakken bayani",
        h2: "Bambanci tsakanin Tabbatarwa da tsohon bincike",
        h3: "Adana hukunci mai duba izinin masani",
        statusLabel: "Misalin gwāji · An dakatar da gwaji"
      },
      command: {
        label: "Jagora",
        audience: "Ƙungiyoyin tsaron abinci da hukumomi",
        description: "Taswirar yanki da ke nuna taƙaitattun bayanai masu ɓoyayyen suna tare da maƙallan launuka da teburin bayanai.",
        h1: "Ɓoyewa idan gonaki ba su kai k ≥ 10 ba",
        h2: "Rarraba bayanan gaske, ƙiyasi da gwaji",
        h3: "Sauyawa tsakanin taswira da tebur",
        statusLabel: "Misalin gwāji · Taswirar rayuwa a rufe"
      },
      research: {
        label: "Bincike",
        audience: "Masana kimiyyar noma da AI",
        description: "Wurin gudanarwa na lasisin bayanai, raba bayanai ba tare da zubewa ba, da sharuɗɗan gwajin samfura.",
        h1: "Matsayin NOT_TRAINED mai dorewa",
        h2: "Babu ƙirƙirar ƙimar daidaito",
        h3: "Gwajin waje mai zaman kansa",
        statusLabel: "Tsari · Babu samfurin da aka horar"
      }
    },
    enginesKicker: "Injina takwas na basira",
    enginesTitle: "Gaskiyar matsayin kowane sashe.",
    groupCapture: "Ɗaukar hoto da ganewa",
    groupEnvironment: "Yanayi da haɗari",
    groupGuidance: "Jagora da taswirar yanki",
    engines: {
      cropVision: { status: "NOT_TRAINED", note: "Tsarin bincike mai tsaro; ba a horar da samfurin gaske ba tukuna." },
      plantHealth: { status: "Yana buƙatar tabbatarwar kimiyya", note: "Yana raba alamun da ba a tabbatar ba daga binciken masani." },
      agroClimate: { status: "Ana buƙatar sabis na waje", note: "Mai karɓar yanayi mai nuna tsohon bayani." },
      geoAgro: { status: "Ana buƙatar sabis na waje", note: "Alamun shuka da aka rufe girgije; ba shaida ita kaɗai ba." },
      pestRisk: { status: "Ƙa'ida kawai", note: "Ƙididdigar haɗarin muhalli mai jiran daidaitawar NARS." },
      cropGrowth: { status: "Ƙa'ida kawai", note: "Tsarin matakan girma da kalandar noma ta wucin gadi." },
      agroAdvisor: { status: "Yana buƙatar tabbatarwar masani", note: "Laburaren harsuna 5 ba intanet mai tsaron amfani da magani." },
      foodSecurity: { status: "Ƙa'ida kawai", note: "Alamomin yanki masu tilasta ɓoyewar k ≥ 10." }
    },
    scienceKicker: "Kimiyya da amana",
    scienceTitle: "Inda hukuncin ɗan adam ke da muhimmanci.",
    scienceBody: "Alama ko canjin shuka na iya samun musabbabai da yawa. Wannan misali yana nuna yadda shaida ke isa ga masani ba tare da hasashen na'ura ko shawarar magani mara tabbas ba.",
    coverBannerAlt: "Tutar GEOBAL INTELLIGENCE a kan layukan gonaki",
    footerNote: "Ganin gwaji kafin fitowa (0.1.0-alpha.1). CropVision NOT_TRAINED · An dakatar da gwaji · Ba a tura ba.",
    backToTop: "Koma sama",
    svgReviewTag: "MISALI · SYN-MZ-014",
    svgReviewHeadline: "Fararen layuka a ganye",
    svgReviewModel: "Matsayin samfuri: NOT_TRAINED",
    svgReviewCause: "Musabbabi: Ba a sani ba — ana buƙatar bincike",
    svgReviewActionsHeading: "Zaɓuɓɓukan masani a Aiyuka (misali kawai, ba maballi ba)",
    svgReviewConfirm: "Tabbatar",
    svgReviewMorePhotos: "Ƙarin hotuna",
    svgReviewReject: "Ƙi",
    svgRegionCaption: "Taswirar misali (k ≥ 10) · Tari ba ya tabbatar da cuta",
    svgRegionCheck: "Duba (n=31)"
  },
  operations: {
    orgScopeNote: "Matsayinka ne ke ƙayyade abin da za ka iya buɗewa a wannan ƙungiya.",
    signInTitle: "Shigar Aiyuka",
    signInDescription: "Shiga da asusun Aiyuka mai izini don loda jerin bincike. Idan ba a shiga ba, ana nuna bayanan gwāji.",
    modeDemo: "Gwāji",
    modeEmpty: "Fanko",
    modeLoading: "Lodawa",
    modeError: "Kuskure"
  },
  research: {
    licensePending: "Ana jiran tabbatarwa da amincewar lasisi",
    licenseNotCollected: "Ba a tattara ba tukuna",
    licenseApproved: "An tabbatar kuma an amince",
    licenseUnknown: "Ba a tabbatar da lasisi ba — an taƙaita"
  },
  command: {
    narrowCellsHeading: "Sassan yanki (danna don dubawa)",
    narrowCellsAria: "Jerin sassan yanki masu alama"
  }
};
