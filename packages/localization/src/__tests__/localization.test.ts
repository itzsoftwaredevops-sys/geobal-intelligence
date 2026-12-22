import { describe, expect, it } from "vitest";
import { DICTIONARIES, SUPPORTED_LOCALES, interpolate } from "../index";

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
});
