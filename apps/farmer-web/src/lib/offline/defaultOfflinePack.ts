import type { OfflineKnowledgePackCache, SupportedLocale } from "@geobal/shared-types";

export const BUNDLED_OFFLINE_KNOWLEDGE_ARTICLES: OfflineKnowledgePackCache["articles"] = [
  {
    articleId: "KB-MAIZE-FAW-001",
    category: "PEST_IPM",
    applicableCrops: ["maize", "sorghum"],
    title: {
      en: "Fall Armyworm W-Pattern Scouting & Cultural Control",
      ha: "Binciken Tsutsar Masara (Fall Armyworm) da Kariyar Al'ada",
      yo: "Àyẹ̀wò Kòkòrò Fall Armyworm àti Ìṣàkóso Àìlòògùn",
      ig: "Nchọgharị Ahụhụ Fall Armyworm na Nchedo Na-abụghị Kemịkalụ",
      fr: "Prospection chenille légionnaire d'automne et lutte culturale"
    },
    summary: {
      en: "Scout 20 plants in a W-pattern for windowpane damage and whorl frass.",
      ha: "Duba shuke-shuke 20 cikin tsarin W don neman alamun ci a ganyen ciki.",
      yo: "Ṣe àyẹ̀wò ewéko 20 ní ìlà W fún àmì ìjẹ lórí ewé tuntun.",
      ig: "Nyochaa osisi 20 n'usoro W maka akara nri ahụhụ n'ime akwụkwọ.",
      fr: "Inspectez 20 plants en W pour détecter les dégâts foliaires et déjections."
    },
    voiceScript: {
      en: "Walk a W-pattern across twenty plants and check inner whorls for feeding marks.",
      ha: "Duba shuke-shuke ashirin a tsarin W don neman alamun tsutsa a ciki.",
      yo: "Ṣe àyẹ̀wò ewéko ogún ní ìlà W fún àmì kòkòrò nínú ewé.",
      ig: "Lelee osisi iri abụọ n'usoro W maka akara ahụhụ n'etiti akwụkwọ.",
      fr: "Parcourez vingt plants en W et vérifiez les cornets foliaires."
    },
    citation: "FAO Fall Armyworm IPM Guidance (Draft — Pending NARS Review)",
    validationStatus: "DRAFT_PENDING_NARS_VALIDATION"
  },
  {
    articleId: "KB-RICE-BORER-003",
    category: "PEST_IPM",
    applicableCrops: ["rice"],
    title: {
      en: "Rice Stem Borer & Gall Midge Field Monitoring",
      ha: "Saka Ido Kan Kwari Masu Huda Tushen Shinkafa",
      yo: "Àbójútó Kòkòrò Afọ́-ìgò Ìrẹsì",
      ig: "Nlekọta Ahụhụ Na-egwupụta Ogwe Osikapa",
      fr: "Suivi des foreurs de tiges et cécidomyie du riz"
    },
    summary: {
      en: "Check tillers for deadhearts and flowering panicles for whiteheads.",
      ha: "Duba tushe don alamun bushewar ciki da fararen kai yayin fitowar iri.",
      yo: "Ṣàyẹ̀wò ìtàn ewéko fún àmì ìkú-àárín àti òdòdó funfun.",
      ig: "Lelee osisi maka deadheart na mkpụrụ ọcha mgbe ọ na-apụta.",
      fr: "Repérez les cœurs morts au tallage et panicules blanches à l'épiaison."
    },
    voiceScript: {
      en: "Check rice tillers weekly for dried central shoots and remove old stubble.",
      ha: "Duba shinkafa mako-mako don ganin busasshen tsakiyar tushe.",
      yo: "Máa ṣàyẹ̀wò ìrẹsì lọ́sọ̀ọ̀sẹ̀ fún àárín ewéko tó gbẹ.",
      ig: "Na-enyocha osikapa kwa izu maka alaka etiti kpọrọ nkụ.",
      fr: "Vérifiez chaque semaine les talles pour détecter les cœurs morts."
    },
    citation: "AfricaRice IPM Field Guide (Draft — Pending NARS Review)",
    validationStatus: "DRAFT_PENDING_NARS_VALIDATION"
  },
  {
    articleId: "KB-SORGHUM-MIDGE-005",
    category: "PEST_IPM",
    applicableCrops: ["sorghum"],
    title: {
      en: "Sorghum Midge & Shoot Fly Cultural Management",
      ha: "Kariyar Dawa Daga Kwari Midge da Shoot Fly",
      yo: "Ìṣàkóso Kòkòrò Ọkà Bàbà (Midge àti Shoot Fly)",
      ig: "Nchịkwa Ahụhụ Ọka Sọrgọm (Midge na Shoot Fly)",
      fr: "Gestion culturale de la cécidomyie et mouche des pousses du sorgho"
    },
    summary: {
      en: "Synchronize planting dates and monitor flowering panicles in early morning.",
      ha: "Daidaita lokacin shuka kuma duba kan dawa da safe lokacin fitowar furen.",
      yo: "Ṣètò àkókò ìgbìn papọ̀ kí o ṣàyẹ̀wò òdòdó ní òwúrọ̀.",
      ig: "Hazie oge ọkụkụ ma lelee isi ọka n'isi ụtụtụ.",
      fr: "Synchronisez les semis et surveillez les panicules le matin."
    },
    voiceScript: {
      en: "Plant sorghum early and uniformly; check flowering heads in early morning.",
      ha: "Shuka dawa da wuri a lokaci guda kuma duba furen da safe.",
      yo: "Gbin ọkà bàbà ní ìbẹ̀rẹ̀ àkókò kí o sì ṣàyẹ̀wò òdòdó ní òwúrọ̀.",
      ig: "Kụọ ọka sọrgọm n'oge ma nyochaa isi ya n'isi ụtụtụ.",
      fr: "Semez tôt et de façon groupée, puis observez les panicules le matin."
    },
    citation: "ICRISAT Sorghum IPM Notes (Draft — Pending NARS Review)",
    validationStatus: "DRAFT_PENDING_NARS_VALIDATION"
  },
  {
    articleId: "KB-GEO-NDVI-010",
    category: "SATELLITE_INTERPRETATION",
    applicableCrops: ["maize", "rice", "sorghum"],
    title: {
      en: "Understanding Satellite NDVI Drops (Non-Diagnostic Rule)",
      ha: "Fahimtar Ragowar NDVI na Tauraron Dan Adam",
      yo: "Òye Ìdínkù NDVI Sátẹ́láìtì (Kì í ṣe Àyẹ̀wò Àrùn)",
      ig: "Nghọta Mbuda NDVI Satịlaịtị (Ọ Bụghị Nkwenye Ọrịa)",
      fr: "Interpréter une baisse de NDVI satellite (non diagnostique)"
    },
    summary: {
      en: "NDVI anomalies signal canopy change; they never confirm crop disease alone.",
      ha: "Sauyin NDVI yana nuna canjin ganye; ba ya tabbatar da cuta shi kadai.",
      yo: "Ìyípadà NDVI fi àyípadà ewé hàn; kì í jẹ́rìí àrùn nìkan.",
      ig: "Mgbanwe NDVI na-egosi mgbanwe akwụkwọ; ọ bụghị nkwenye ọrịa.",
      fr: "Une anomalie NDVI signale un stress végétal, jamais une maladie seule."
    },
    voiceScript: {
      en: "A satellite NDVI drop is a scouting clue, never a disease confirmation.",
      ha: "Raguwar NDVI alama ce ta bincike, ba tabbacin cuta ba.",
      yo: "Ìdínkù NDVI jẹ́ àmì láti ṣàyẹ̀wò oko, kì í ṣe ẹ̀rí àrùn.",
      ig: "Mbuda NDVI bụ ihe ngosi nyocha, ọ bụghị nkwenye ọrịa.",
      fr: "Une baisse de NDVI invite à inspecter la parcelle, sans confirmer de maladie."
    },
    citation: "GEOBAL Earth Observation Interpretation Standard (Draft)",
    validationStatus: "DRAFT_PENDING_NARS_VALIDATION"
  },
  {
    articleId: "KB-SAFETY-PEST-012",
    category: "SAFETY_GOVERNANCE",
    applicableCrops: ["maize", "rice", "sorghum"],
    title: {
      en: "Chemical Safety Governance & Mandatory Human Referral",
      ha: "Tsarin Tsaro Kan Magungunan Kwari da Tura wa Masani",
      yo: "Ìlànà Ààbò Oògùn Apakòkòrò àti Ìtọ́ka sí Onímọ̀",
      ig: "Iwu Nchekwa Kemịkalụ na Ntụgharị Maka Ọkachamara",
      fr: "Gouvernance sécurité pesticides et orientation vers un expert"
    },
    summary: {
      en: "Never use banned chemicals or unverified dosages; consult registered labels.",
      ha: "Kada a yi amfani da haramtattun magunguna; bi shawarar masanin noma.",
      yo: "Má lo oògùn tó léwu tàbí ìwọ̀n àìdánilójú; béèrè lọ́wọ́ onímọ̀.",
      ig: "Ejila ọgwụ amachibidoro ma ọ bụ ọ̀tụ̀tụ̀ na-edoghị anya.",
      fr: "N'utilisez jamais de produits interdits ou dosages non vérifiés."
    },
    voiceScript: {
      en: "Never use banned chemicals or guessed doses; always ask a licensed agronomist.",
      ha: "Kada a yi amfani da haramtaccen magani; tuntubi masanin noma koyaushe.",
      yo: "Má ṣe lo oògùn tí a fòfin dè; bá onímọ̀ ọ̀gbìn sọ̀rọ̀ nígbà gbogbo.",
      ig: "Ejila kemịkalụ amachibidoro; jụọ ọkachamara ọrụ ugbo mgbe niile.",
      fr: "N'utilisez jamais de produits interdits ni de doses estimées sans agronome."
    },
    citation: "WHO/FAO International Code of Conduct on Pesticide Management",
    validationStatus: "DRAFT_PENDING_NARS_VALIDATION"
  }
];

export function buildBundledOfflinePack(locale: SupportedLocale): OfflineKnowledgePackCache {
  return {
    packVersion: "geobal-kb-2026.12-draft-bundled",
    languageCode: locale,
    contentSha256: "bundled-fallback-sync-when-online",
    downloadedAt: "2026-12-22T00:00:00.000Z",
    source: "BUNDLED_FALLBACK",
    articles: BUNDLED_OFFLINE_KNOWLEDGE_ARTICLES
  };
}
