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
    simulatedBannerBody: "Ces enregistrements sont synthétiques pour l'aperçu Phase 1 (is_simulated = true) — ni rapports réels ni statistiques mondiales.",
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
    offlineToggle: "Simuler hors ligne"
  },
  discover: {
    navHowItWorks: "Fonctionnement",
    navWorkspaces: "Espaces",
    navScience: "Science",
    navDemoCta: "Voir la démo",
    kicker: "Intelligence agricole",
    headlineLine1: "D'une feuille",
    headlineLine2: "au paysage.",
    subtitle: "Suivez les observations culturales du champ jusqu'à la revue d'expert et aux cartes régionales de sécurité alimentaire.",
    primaryCta: "Explorer la démo",
    secondaryCta: "Voir les espaces",
    ribbonLink: "Suivre un relevé terrain",
    ribbonBadge: "Aperçu illustratif · Données synthétiques",
    syntheticLabel: "Données synthétiques",
    safetyStatement: "CropVision n'est pas entraîné. Cette démonstration ne diagnostique aucune maladie.",
    stageField: "Champ",
    stageReview: "Revue",
    stageRegion: "Région",
    back: "Retour",
    next: "Suivant",
    reset: "Réinitialiser",
    openFarmerWorkspace: "Ouvrir l'espace Agriculteur"
  }
};
