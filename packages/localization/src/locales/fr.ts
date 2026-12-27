import type { TranslationDictionary } from "../types";

export const fr: TranslationDictionary = {
  brand: {
    name: "GEOBAL INTELLIGENCE",
    tagline: "L'intelligence pour chaque ferme. La sécurité pour chaque récolte.",
    farmerApp: "GEOBAL AGRICULTEUR",
    operationsApp: "GEOBAL OPÉRATIONS",
    commandApp: "GEOBAL COMMAND",
    researchApp: "GEOBAL RECHERCHE"
  },
  common: {
    language: "Langue",
    themeLight: "Clair",
    themeDark: "Sombre",
    retry: "Réessayer",
    close: "Fermer",
    save: "Enregistrer",
    cancel: "Annuler",
    loading: "Chargement des données...",
    emptyTitle: "Aucun enregistrement",
    emptyDescription: "Connectez le backend ou enregistrez une première parcelle pour afficher des données réelles.",
    errorTitle: "Impossible de charger les données",
    requestIdLabel: "ID de requête",
    skipToContent: "Aller au contenu principal",
    menu: "Menu",
    viewAll: "Tout voir"
  },
  states: {
    simulatedBannerTitle: "DONNÉES DE DÉMONSTRATION SIMULÉES",
    simulatedBannerBody: "Les enregistrements affichés sont des données d'exemple pour aperçu — ni rapports réels ni statistiques mondiales.",
    simulatedBadge: "SIMULÉ",
    offlineBannerTitle: "Hors ligne — données en cache",
    offlineBannerBody: "Affichage des données mises à jour le {{timestamp}}. La météo et le satellite en direct nécessitent une connexion.",
    ndviDisclaimerTitle: "Avis scientifique",
    ndviDisclaimerBody: "Les anomalies de végétation (NDVI/EVI/NDWI) signalent un stress non spécifique et ne confirment jamais à elles seules une maladie.",
    notTrainedTitle: "Statut du modèle : NOT_TRAINED",
    notTrainedBody: "Aucun modèle CropVision validé n'est enregistré pour cette culture. Les prédictions sont désactivées jusqu'à évaluation indépendante.",
    modelUnavailableTitle: "Statut du modèle : MODEL_UNAVAILABLE",
    modelUnavailableBody: "Le service d'inférence est temporairement inaccessible. Enregistrez la photo ou demandez l'avis d'un agronome.",
    uncertainTitle: "Résultat incertain — révision humaine requise",
    uncertainBody: "La confiance est inférieure au seuil validé ou l'image est hors distribution. Ne considérez pas ceci comme un diagnostic confirmé.",
    predictedTitle: "Résultat de dépistage IA (non confirmé)",
    predictedBody: "Le modèle {{version}} a produit un signal ({{confidence}}%). Confirmez auprès d'un agronome qualifié avant d'agir.",
    askAgronomist: "Demander l'avis d'un agronome"
  },
  crops: {
    maize: "Maïs",
    rice: "Riz",
    sorghum: "Sorgho"
  },
  nav: {
    home: "Accueil",
    farms: "Fermes",
    scan: "Scanner",
    advisor: "Conseiller",
    more: "Plus",
    overview: "Aperçu",
    surveillance: "Surveillance",
    monitoring: "Suivi",
    reports: "Rapports",
    commandConsole: "Carte Command",
    models: "Modèles",
    datasets: "Jeux de données",
    evaluation: "Évaluation"
  },
  sync: {
    synced: "Synchronisé",
    pendingUpload: "En attente d'envoi",
    syncFailed: "Échec de sync",
    offlineCached: "Cache hors ligne"
  },
  preview: {
    demoMode: "Aperçu Démo (SIMULATED)",
    baselineEmpty: "Base vide",
    loadingState: "Chargement",
    errorState: "Erreur",
    offlineToggle: "Simuler hors ligne",
    demoControls: "Commandes de démo"
  },
  discover: {
    navPrimaryAria: "Navigation principale",
    navMobileAria: "Navigation mobile",
    navHowItWorks: "Fonctionnement",
    navWorkspaces: "Espaces",
    navScience: "Science",
    navDemoCta: "Explorer la démo",
    kicker: "Intelligence agricole",
    headlineLine1: "D'une feuille",
    headlineLine2: "au paysage.",
    subtitle: "Suivez les observations culturales du champ jusqu'à la revue d'expert et aux cartes régionales de sécurité alimentaire.",
    primaryCta: "Explorer la démo",
    secondaryCta: "Voir les espaces",
    globeAlt: "Illustration sculpturale de parcelles agricoles enveloppées d'une feuille de maïs",
    ribbonLink: "Suivre un relevé terrain",
    ribbonBadge: "Exemple synthétique · Aperçu illustratif",
    syntheticLabel: "Exemple synthétique",
    safetyStatement: "CropVision n'est pas entraîné. Cette démonstration ne diagnostique aucune maladie.",
    storyKicker: "Récit interactif",
    storyTitle: "Une observation. Trois vues.",
    storyIntro: "Suivez un relevé de maïs fictif de la saisie hors ligne à la revue d'expert et à l'agrégation régionale. Aucun appel réseau ni écriture de file n'a lieu ici.",
    caseBadge: "Dossier SYN-MZ-014 · Parcelle fictive de maïs",
    whatChangesLabel: "Ce qui change ici",
    stageGroupAria: "Étape de l'observation synthétique",
    stageField: "Champ",
    stageReview: "Revue",
    stageRegion: "Région",
    back: "Retour",
    next: "Suivant",
    reset: "Réinitialiser",
    stages: {
      field: {
        eyebrow: "01 · Observation terrain · Données d'exemple",
        heading: "Enregistré localement",
        body: "Un agriculteur note des stries pâles sur une feuille de maïs fictive (SYN-MZ-014). Le relevé reste en file locale sans envoi, coordonnée réelle ni conseil de traitement.",
        whatChanges: "Crée un brouillon local sur l'appareil avec compression photo avant synchronisation.",
        meta: "État de la file : Brouillon local uniquement · Aucun réseau",
        caption: "Grille de parcelles illustrative (disposition fictive)",
        svgAria: "Grille illustrative de maïs fictif montrant un marqueur local"
      },
      review: {
        eyebrow: "02 · Revue d'expert · Données d'exemple",
        heading: "En attente d'arbitrage humain",
        body: "Après synchronisation simulée, SYN-MZ-014 entre dans la file agronome avec notes terrain et qualité d'image. Sa cause reste inconnue avant revue qualifiée.",
        whatChanges: "Transfère le même dossier de maïs dans une file autorisée sans déclarer de maladie.",
        meta: "Statut : POSSIBLE_SYMPTOM · Revue humaine requise",
        caption: "Dossier de revue illustratif (non confirmé)",
        svgAria: "Dossier de revue montrant une cause inconnue en attente d'agronome"
      },
      region: {
        eyebrow: "03 · Synthèse régionale · Données d'exemple",
        heading: "Une tendance à vérifier",
        body: "SYN-MZ-014 est regroupé avec des relevés anonymisés (k ≥ 10 fermes) pour orienter les inspections terrain. Un foyer seul ne confirme jamais une maladie.",
        whatChanges: "Supprime l'identité et les coordonnées des fermes pour afficher uniquement k ≥ 10.",
        meta: "Agrégation : Cellule large · Fermes individuelles masquées",
        caption: "Agrégat spatial illustratif (non satellite)",
        svgAria: "Grille régionale illustrative montrant un agrégat anonymisé"
      }
    },
    workspacesKicker: "Espaces de la plateforme",
    workspacesTitleLead: "Une vue partagée de la ",
    workspacesTitleAccent: "santé des cultures.",
    workspacesTablistAria: "Espaces GEOBAL",
    standaloneNote: "Espace séparé de la suite GEOBAL (aperçu d'exemple ; pilote terrain non autorisé).",
    openFarmerWorkspace: "Ouvrir l'espace Agriculteur",
    workspaces: {
      farmer: {
        label: "Agriculteur",
        audience: "Petits et grands exploitants",
        description: "Application mobile pensée pour le plein soleil et les réseaux faibles : capture photo, file d'attente et guides hors ligne.",
        h1: "File locale isolée par compte",
        h2: "Compression photo et retrait des métadonnées",
        h3: "Porte de dépistage NOT_TRAINED honnête",
        statusLabel: "Aperçu synthétique · Hors ligne"
      },
      operations: {
        label: "Opérations",
        audience: "Agronomes et agents de terrain",
        description: "Poste de triage associant détails terrain, contexte cultural et confirmation explicite contrôlée par rôle.",
        h1: "File filtrée liste et détail",
        h2: "Distinction claire entre Confirmer et historique",
        h3: "Persistance des revues soumise au rôle",
        statusLabel: "Aperçu synthétique · Pilote bloqué"
      },
      command: {
        label: "Command",
        audience: "Sécurité alimentaire et institutions",
        description: "Console régionale cartographique exposant uniquement des cellules anonymisées avec légendes, provenance et tableau accessible.",
        h1: "Masquage d'anonymat k ≥ 10 fermes",
        h2: "Séparation observé / estimé / simulé",
        h3: "Bascule carte et tableau au clavier",
        statusLabel: "Aperçu synthétique · Tuiles inactives"
      },
      research: {
        label: "Recherche",
        audience: "Chercheurs agricoles et IA",
        description: "Espace de gouvernance pour licences de jeux de données, découpages anti-fuite et prérequis d'évaluation.",
        h1: "Base NOT_TRAINED persistante",
        h2: "Zéro métrique ou courbe fabriquée",
        h3: "Validation externe indépendante requise",
        statusLabel: "Structure · Aucun modèle entraîné"
      }
    },
    enginesKicker: "Huit moteurs d'intelligence",
    enginesTitle: "Statut honnête pour chaque module.",
    groupCapture: "Capture et diagnostic",
    groupEnvironment: "Environnement et risque",
    groupGuidance: "Conseil et vue régionale",
    engines: {
      cropVision: { status: "NOT_TRAINED", note: "Infrastructure d'inférence isolée ; aucun modèle entraîné." },
      plantHealth: { status: "Validation scientifique requise", note: "Sépare les symptômes non confirmés des revues d'expert." },
      agroClimate: { status: "Fournisseur externe requis", note: "Adaptateur météo avec gestion explicite de l'obsolescence." },
      geoAgro: { status: "Fournisseur externe requis", note: "Indices de végétation masqués nuages ; jamais preuve isolée." },
      pestRisk: { status: "Heuristique uniquement", note: "Score de risque environnemental en attente de calibration NARS." },
      cropGrowth: { status: "Heuristique uniquement", note: "Calendriers culturaux provisoires et indicateurs de stade." },
      agroAdvisor: { status: "Validation d'expert requise", note: "Bibliothèque hors ligne en 5 langues avec garde-fous." },
      foodSecurity: { status: "Heuristique uniquement", note: "Indicateurs régionaux appliquant l'anonymat k ≥ 10." }
    },
    scienceKicker: "Science et confiance",
    scienceTitle: "Là où le jugement humain compte.",
    scienceBody: "Un symptôme ou une baisse d'indice de végétation peut avoir plusieurs causes. Cet aperçu montre comment les éléments parviennent à un expert sans diagnostic automatisé.",
    coverBannerAlt: "Bannière GEOBAL INTELLIGENCE sur courbes topographiques agricoles",
    footerNote: "Aperçu pré-version (0.1.0-alpha.1). CropVision NOT_TRAINED · Pilote en pause · Non déployé.",
    backToTop: "Haut de page",
    svgReviewTag: "DOSSIER SYNTHÉTIQUE · SYN-MZ-014",
    svgReviewHeadline: "Stries foliaires pâles",
    svgReviewModel: "Statut modèle : NOT_TRAINED",
    svgReviewCause: "Cause : Inconnue — revue requise",
    svgReviewActionsHeading: "Options de l'expert dans Opérations (illustratif, non interactif)",
    svgReviewConfirm: "Confirmer",
    svgReviewMorePhotos: "Plus de photos",
    svgReviewReject: "Rejeter",
    svgRegionCaption: "Grille illustrative (k ≥ 10) · Un foyer ne confirme pas une maladie",
    svgRegionCheck: "Vérifier (n=31)"
  },
  operations: {
    orgScopeNote: "Votre rôle détermine ce à quoi vous pouvez accéder dans cette organisation.",
    signInTitle: "Connexion Opérations",
    signInDescription: "Connectez-vous avec un compte Opérations autorisé pour charger la file de revue. Hors connexion, des données synthétiques sont affichées.",
    modeDemo: "Démo",
    modeEmpty: "Vide",
    modeLoading: "Chargement",
    modeError: "Erreur"
  },
  research: {
    licensePending: "Vérification et approbation de licence en attente",
    licenseNotCollected: "Pas encore collecté",
    licenseApproved: "Vérifié et approuvé",
    licenseUnknown: "Statut de licence non vérifié — restreint"
  },
  command: {
    narrowCellsHeading: "Cellules régionales (touchez pour inspecter)",
    narrowCellsAria: "Liste indexée des cellules régionales"
  }
};
