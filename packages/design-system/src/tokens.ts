export const BRAND_COLORS = {
  forest950: "#10291F",
  primary700: "#1E6B45",
  harvest500: "#45A56B",
  gold500: "#D6A84B",
  canvasWarm: "#F7F8F3",
  surfaceWhite: "#FFFFFF",
  ink900: "#18251D",
  ink500: "#69766D"
} as const;

export interface SemanticTokenSet {
  bgCanvas: string;
  bgSurface: string;
  bgSurfaceElevated: string;
  bgSubtle: string;
  borderSubtle: string;
  textPrimary: string;
  textSecondary: string;
  brandPrimary: string;
  brandPrimaryFg: string;
  brandAccent: string;
  brandAccentFg: string;
  statusHealthy: string;
  statusWarning: string;
  statusDanger: string;
  statusInfo: string;
  statusSimulated: string;
  sidebarBg: string;
  sidebarText: string;
  sidebarMuted: string;
  sidebarBorder: string;
}

/**
 * Light mode semantic tokens verified against WCAG 2.1 AA (>= 4.5:1 for normal text).
 * Note: textSecondary uses #56635A (adjusted from raw #69766D for >= 5.5:1 on warm canvas)
 * and statusWarning uses #8A5E0B (adjusted from #B07D1E for >= 4.9:1 on light surfaces).
 */
export const LIGHT_TOKENS: SemanticTokenSet = {
  bgCanvas: "#F7F8F3",
  bgSurface: "#FFFFFF",
  bgSurfaceElevated: "#FFFFFF",
  bgSubtle: "#EDF0E8",
  borderSubtle: "#D5DCD3",
  textPrimary: "#18251D",
  textSecondary: "#56635A",
  brandPrimary: "#1E6B45",
  brandPrimaryFg: "#FFFFFF",
  brandAccent: "#D6A84B",
  brandAccentFg: "#10291F",
  statusHealthy: "#1E6B45",
  statusWarning: "#8A5E0B",
  statusDanger: "#B43C2E",
  statusInfo: "#1F5B70",
  statusSimulated: "#5F4391",
  sidebarBg: "#10291F",
  sidebarText: "#F2F5F1",
  sidebarMuted: "#A7B8AC",
  sidebarBorder: "#234737"
};

/**
 * Dark mode semantic tokens verified against WCAG 2.1 AA (>= 4.5:1 for normal text).
 */
export const DARK_TOKENS: SemanticTokenSet = {
  bgCanvas: "#0B1510",
  bgSurface: "#10291F",
  bgSurfaceElevated: "#163629",
  bgSubtle: "#132E22",
  borderSubtle: "#254B3A",
  textPrimary: "#F2F5F1",
  textSecondary: "#A7B8AC",
  brandPrimary: "#45A56B",
  brandPrimaryFg: "#0B1510",
  brandAccent: "#E2B963",
  brandAccentFg: "#10291F",
  statusHealthy: "#5CC483",
  statusWarning: "#E2B963",
  statusDanger: "#F08A7D",
  statusInfo: "#7CC0DB",
  statusSimulated: "#C7B2EB",
  sidebarBg: "#08100C",
  sidebarText: "#F2F5F1",
  sidebarMuted: "#9EB2A4",
  sidebarBorder: "#1E3D2F"
};

export const FONT_STACKS = {
  sans: "'Inter', system-ui, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",
  display: "'Manrope', 'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif",
  mono: "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', monospace"
} as const;
