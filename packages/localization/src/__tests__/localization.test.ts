import { describe, expect, it } from "vitest";
import {
  DICTIONARIES,
  SUPPORTED_LOCALES,
  TRANSLATION_REVIEW_STATUS,
  formatDate,
  formatNumber,
  interpolate,
  resolveLocale
} from "../index";
import {
  PUBLIC_DICTIONARIES,
  PUBLIC_SUPPORTED_LOCALES,
  PUBLIC_TRANSLATION_REVIEW_STATUS
} from "../public";

function flattenKeys(obj: Record<string, unknown>, prefix = ""): string[] {
  const keys: string[] = [];
  for (const [k, v] of Object.entries(obj)) {
    const fullKey = prefix ? `${prefix}.${k}` : k;
    if (v && typeof v === "object" && !Array.isArray(v)) {
      keys.push(...flattenKeys(v as Record<string, unknown>, fullKey));
    } else {
      keys.push(fullKey);
    }
  }
  return keys.sort();
}

function getValue(obj: Record<string, unknown>, path: string): unknown {
  return path.split(".").reduce<unknown>((acc, key) => {
    if (acc && typeof acc === "object") {
      return (acc as Record<string, unknown>)[key];
    }
    return undefined;
  }, obj);
}

describe("localization dictionaries", () => {
  it("has complete key parity and non-empty strings across en, ha, yo, ig, fr", () => {
    const enKeys = flattenKeys(DICTIONARIES.en as unknown as Record<string, unknown>);
    expect(enKeys.length).toBeGreaterThan(40);

    for (const locale of SUPPORTED_LOCALES) {
      const dict = DICTIONARIES[locale] as unknown as Record<string, unknown>;
      const keys = flattenKeys(dict);
      expect(keys, `Key mismatch in locale: ${locale}`).toEqual(enKeys);

      for (const key of keys) {
        const value = getValue(dict, key);
        expect(typeof value, `${locale}.${key} should be string`).toBe("string");
        expect((value as string).trim().length, `${locale}.${key} must not be empty`).toBeGreaterThan(0);
      }
    }
  });

  it("interpolates template parameters cleanly", () => {
    expect(
      interpolate(DICTIONARIES.en.states.offlineBannerBody, { timestamp: "2026-12-22 10:00 UTC" })
    ).toContain("2026-12-22 10:00 UTC");
    expect(
      interpolate(DICTIONARIES.fr.states.predictedBody, { version: "v0.1", confidence: 72 })
    ).toContain("72%");
  });

  it("falls back deterministically for unsupported locales and exposes review status", () => {
    expect(resolveLocale("ha")).toBe("ha");
    expect(resolveLocale("  FR  ")).toBe("fr");
    expect(resolveLocale("klingon")).toBe("en");
    expect(resolveLocale(null)).toBe("en");
    expect(resolveLocale(undefined)).toBe("en");

    expect(TRANSLATION_REVIEW_STATUS.en).toBe("AUTHORED_PRIMARY");
    expect(TRANSLATION_REVIEW_STATUS.ha).toBe("UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW");
    expect(TRANSLATION_REVIEW_STATUS.yo).toBe("UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW");
    expect(TRANSLATION_REVIEW_STATUS.ig).toBe("UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW");
    expect(TRANSLATION_REVIEW_STATUS.fr).toBe("UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW");

    expect(formatDate("not-a-date", "en")).toBe("not-a-date");
    expect(formatDate("2026-12-27T00:00:00Z", "en")).toContain("2026");
    expect(formatNumber(1234, "en")).toContain("1");
    expect(formatNumber(Number.NaN, "en")).toBe("—");
  });

  it("removes stale Phase 1 and raw is_simulated flags from user-facing copy across all 5 locales (A2-03)", () => {
    for (const locale of SUPPORTED_LOCALES) {
      expect(DICTIONARIES[locale].states.simulatedBannerBody).not.toMatch(/Phase 1|is_simulated/i);
      expect(DICTIONARIES[locale].discover.stages.field.eyebrow).not.toMatch(/is_simulated/i);
      expect(DICTIONARIES[locale].discover.stages.review.eyebrow).not.toMatch(/is_simulated/i);
      expect(DICTIONARIES[locale].discover.stages.region.eyebrow).not.toMatch(/is_simulated/i);
      expect(DICTIONARIES[locale].discover.standaloneNote).not.toMatch(/monorepo/i);
      expect(DICTIONARIES[locale].discover.svgReviewActionsHeading.length).toBeGreaterThan(8);
      expect(DICTIONARIES[locale].discover.navDemoCta).toBe(DICTIONARIES[locale].discover.primaryCta);
    }
  });

  it("localizes provenance, charts, Operations overview, and Research access scope with intact placeholders (A4)", () => {
    for (const locale of SUPPORTED_LOCALES) {
      const d = DICTIONARIES[locale];
      expect(d.charts.ndviAriaLabel).toContain("{{title}}");
      expect(interpolate(d.charts.ndviAriaLabel, { title: "NDVI-X" })).toContain("NDVI-X");
      expect(d.charts.severityAriaLabel).toContain("{{title}}");
      expect(interpolate(d.charts.severityAriaLabel, { title: "SEV-X" })).toContain("SEV-X");
      expect(d.charts.ndviValidScl).toContain("70");
      expect(d.operations.previewErrorMessage).toContain("/api/v1/diagnoses/review-queue");
      expect(d.research.accessScopeNote).not.toMatch(/RESEARCHER\s*\/\s*GLOBAL_ADMIN/i);
      expect(d.research.accessScopeNote).not.toMatch(/\bMFA\b/);
    }
    expect(TRANSLATION_REVIEW_STATUS.en).toBe("AUTHORED_PRIMARY");
    expect(TRANSLATION_REVIEW_STATUS.fr).toBe("UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW");
    expect(TRANSLATION_REVIEW_STATUS.ha).toBe("UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW");
    expect(TRANSLATION_REVIEW_STATUS.ig).toBe("UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW");
    expect(TRANSLATION_REVIEW_STATUS.yo).toBe("UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW");
  });

  it("localizes static 404 and illustrative workspace previews with zero suppressed raw values (Milestone B)", () => {
    for (const locale of SUPPORTED_LOCALES) {
      const d = DICTIONARIES[locale].discover;
      expect(d.notFoundEyebrow).toContain("404");
      expect(d.notFoundTitle.trim().length).toBeGreaterThan(8);
      expect(d.notFoundBody.trim().length).toBeGreaterThan(20);
      expect(d.notFoundHomeCta.trim().length).toBeGreaterThan(4);
      expect(d.previewFarmerLine1).toContain("SYN-MZ-014");
      expect(d.previewFarmerLine2).toContain("NOT_TRAINED");
      expect(d.previewOperationsLine1).toContain(d.previewOperationsStatus);
      expect(d.previewOperationsLine1).not.toContain("POSSIBLE_SYMPTOM");
      expect(d.previewResearchLine1).toContain("NOT_TRAINED");
      expect(d.previewCommandZero).toContain("0");
      expect(d.previewCommandSuppressed).toContain("k < 10");
      const previewBlob = [
        d.previewCommandSvgAria,
        d.previewCommandCaption,
        d.previewCommandZero,
        d.previewCommandMissing,
        d.previewCommandCloud,
        d.previewCommandSuppressed
      ].join(" ");
      expect(previewBlob).not.toMatch(/n=9|0\.46/);
    }
    expect(TRANSLATION_REVIEW_STATUS.en).toBe("AUTHORED_PRIMARY");
    expect(TRANSLATION_REVIEW_STATUS.ha).toBe("UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW");
    expect(TRANSLATION_REVIEW_STATUS.yo).toBe("UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW");
    expect(TRANSLATION_REVIEW_STATUS.ig).toBe("UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW");
    expect(TRANSLATION_REVIEW_STATUS.fr).toBe("UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW");
  });

  it("isolates public dictionaries from operational API endpoints and preserves key parity (B.1E)", () => {
    const enPublicKeys = flattenKeys(PUBLIC_DICTIONARIES.en as unknown as Record<string, unknown>);
    expect(PUBLIC_SUPPORTED_LOCALES).toEqual(SUPPORTED_LOCALES);
    expect(PUBLIC_TRANSLATION_REVIEW_STATUS).toEqual(TRANSLATION_REVIEW_STATUS);

    for (const locale of PUBLIC_SUPPORTED_LOCALES) {
      const pub = PUBLIC_DICTIONARIES[locale] as unknown as Record<string, unknown>;
      expect(flattenKeys(pub), `Public key mismatch in ${locale}`).toEqual(enPublicKeys);
      const serialized = JSON.stringify(pub);
      expect(serialized, `Public dictionary ${locale} leaked /api/v1/`).not.toMatch(/\/api\/v1\//i);
      expect(serialized, `Public dictionary ${locale} leaked operational keys`).not.toMatch(
        /previewErrorMessage|review-queue|data_access_grants|InMemorySessionStore|OfflineProvider/i
      );
      expect(PUBLIC_DICTIONARIES[locale].discover.navEngines.trim().length).toBeGreaterThan(2);
      expect(PUBLIC_DICTIONARIES[locale].discover.footerNavAria.trim().length).toBeGreaterThan(4);
      expect(PUBLIC_DICTIONARIES[locale].discover.enginesTitle.trim().length).toBeGreaterThan(8);
    }
    expect(PUBLIC_DICTIONARIES.en.discover.stages.field.eyebrow).toMatch(/Example offline draft/i);
    expect(PUBLIC_DICTIONARIES.en.discover.stages.field.heading).toBe("An offline field report");
    expect(PUBLIC_DICTIONARIES.en.discover.stages.review.heading).toBe("Awaiting expert review");
    expect(PUBLIC_DICTIONARIES.en.discover.stages.field.body).toMatch(
      /In the Farmer app, a grower could save this report for later\. This demo saves no report\./i
    );
    expect(PUBLIC_DICTIONARIES.en.discover.enginesTitle).toBe("Eight engines. One connected platform.");
    expect(PUBLIC_DICTIONARIES.en.discover.previewResearchLine2).toBe(
      "Performance results will appear after independent evaluation."
    );
    for (const locale of PUBLIC_SUPPORTED_LOCALES) {
      const serialized = JSON.stringify(PUBLIC_DICTIONARIES[locale]);
      expect(serialized, `Public dictionary ${locale} leaked raw POSSIBLE_SYMPTOM`).not.toContain(
        "POSSIBLE_SYMPTOM"
      );
      const d = PUBLIC_DICTIONARIES[locale].discover;
      expect(d.privacyKicker.trim().length).toBeGreaterThan(4);
      expect(d.privacyTitle.trim().length).toBeGreaterThan(8);
      expect(d.privacyP4).toContain("geobal.locale");
      expect(d.privacyHostNote.trim().length).toBeGreaterThan(20);
      expect(d.reviewCardAria).toContain("SYN-MZ-014");
      expect(d.reviewCardAria).toContain("NOT_TRAINED");
    }
  });
});
