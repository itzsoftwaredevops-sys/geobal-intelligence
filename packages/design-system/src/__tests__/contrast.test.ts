import { describe, expect, it } from "vitest";
import {
  DARK_TOKENS,
  LIGHT_TOKENS,
  getContrastRatio,
  meetsWcagAA,
  type SemanticTokenSet
} from "../index";

function assertSemanticContrast(mode: string, tokens: SemanticTokenSet) {
  const surfaces = [
    ["bgCanvas", tokens.bgCanvas],
    ["bgSurface", tokens.bgSurface],
    ["bgSurfaceElevated", tokens.bgSurfaceElevated],
    ["bgSubtle", tokens.bgSubtle]
  ] as const;

  const foregrounds = [
    ["textPrimary", tokens.textPrimary],
    ["textSecondary", tokens.textSecondary],
    ["statusHealthy", tokens.statusHealthy],
    ["statusWarning", tokens.statusWarning],
    ["statusDanger", tokens.statusDanger],
    ["statusInfo", tokens.statusInfo],
    ["statusSimulated", tokens.statusSimulated]
  ] as const;

  for (const [fgName, fgHex] of foregrounds) {
    for (const [bgName, bgHex] of surfaces) {
      const ratio = getContrastRatio(fgHex, bgHex);
      expect(
        meetsWcagAA(fgHex, bgHex),
        `${mode}: ${fgName} (${fgHex}) on ${bgName} (${bgHex}) ratio=${ratio.toFixed(2)} < 4.5`
      ).toBe(true);
    }
  }

  expect(
    meetsWcagAA(tokens.brandPrimaryFg, tokens.brandPrimary),
    `${mode}: brandPrimaryFg on brandPrimary ratio=${getContrastRatio(tokens.brandPrimaryFg, tokens.brandPrimary).toFixed(2)}`
  ).toBe(true);

  expect(
    meetsWcagAA(tokens.brandAccentFg, tokens.brandAccent),
    `${mode}: brandAccentFg on brandAccent ratio=${getContrastRatio(tokens.brandAccentFg, tokens.brandAccent).toFixed(2)}`
  ).toBe(true);

  expect(
    meetsWcagAA(tokens.sidebarText, tokens.sidebarBg),
    `${mode}: sidebarText on sidebarBg ratio=${getContrastRatio(tokens.sidebarText, tokens.sidebarBg).toFixed(2)}`
  ).toBe(true);

  expect(
    meetsWcagAA(tokens.sidebarMuted, tokens.sidebarBg),
    `${mode}: sidebarMuted on sidebarBg ratio=${getContrastRatio(tokens.sidebarMuted, tokens.sidebarBg).toFixed(2)}`
  ).toBe(true);
}

describe("design-system WCAG 2.1 AA contrast compliance", () => {
  it("passes AA (>= 4.5:1) for all light-mode semantic token pairs", () => {
    assertSemanticContrast("light", LIGHT_TOKENS);
  });

  it("passes AA (>= 4.5:1) for all dark-mode semantic token pairs", () => {
    assertSemanticContrast("dark", DARK_TOKENS);
  });

  it("passes AA (>= 4.5:1) for editorial hero canopy surfaces", () => {
    expect(meetsWcagAA("#F1F4EC", "#051916")).toBe(true);
    expect(meetsWcagAA("#B4E9C4", "#051916")).toBe(true);
    expect(meetsWcagAA("#C8DED3", "#051916")).toBe(true);
    expect(meetsWcagAA("#051916", "#B4E9C4")).toBe(true);
    expect(meetsWcagAA("#10382F", "#F1F4EC")).toBe(true);
    expect(meetsWcagAA("#10382F", "#DCEBE1")).toBe(true);
  });

  it("throws on malformed hex values", () => {
    expect(() => getContrastRatio("not-a-hex", "#FFFFFF")).toThrow();
  });
});
