export const BRAND_COLORS = {
  canopy950: "#051916",
  forest950: "#051916",
  forest900: "#10382F",
  primary700: "#1E6B45",
  teal700: "#285F64",
  leaf500: "#518F66",
  harvest500: "#518F66",
  mint200: "#B4E9C4",
  gold500: "#D6A84B",
  paperWarm: "#F1F4EC",
  canvasWarm: "#F1F4EC",
  surfaceWhite: "#FFFFFF",
  ink900: "#10382F",
  ink500: "#51635B"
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
 * Light mode semantic tokens derived from the official GEOBAL artwork
 * and verified against WCAG 2.1/2.2 AA (>= 4.5:1 for normal text).
 */
export const LIGHT_TOKENS: SemanticTokenSet = {
  bgCanvas: "#F1F4EC",
  bgSurface: "#FFFFFF",
  bgSurfaceElevated: "#FFFFFF",
  bgSubtle: "#E4EAE0",
  borderSubtle: "#C8D3C6",
  textPrimary: "#10382F",
  textSecondary: "#455952",
  brandPrimary: "#10382F",
  brandPrimaryFg: "#F1F4EC",
  brandAccent: "#285F64",
  brandAccentFg: "#F1F4EC",
  statusHealthy: "#1B5E3F",
  statusWarning: "#835308",
  statusDanger: "#A43326",
  statusInfo: "#1F5563",
  statusSimulated: "#573C8A",
  sidebarBg: "#051916",
  sidebarText: "#F1F4EC",
  sidebarMuted: "#A5C4B6",
  sidebarBorder: "#173C33"
};

/**
 * Dark mode semantic tokens derived from the official GEOBAL artwork
 * and verified against WCAG 2.1/2.2 AA (>= 4.5:1 for normal text).
 */
export const DARK_TOKENS: SemanticTokenSet = {
  bgCanvas: "#051916",
  bgSurface: "#0B2420",
  bgSurfaceElevated: "#10382F",
  bgSubtle: "#0D2B25",
  borderSubtle: "#214A40",
  textPrimary: "#F1F4EC",
  textSecondary: "#B1C9BD",
  brandPrimary: "#B4E9C4",
  brandPrimaryFg: "#051916",
  brandAccent: "#7FC5A1",
  brandAccentFg: "#051916",
  statusHealthy: "#8EE0AE",
  statusWarning: "#F0C36D",
  statusDanger: "#F49A8E",
  statusInfo: "#8BD0E0",
  statusSimulated: "#CDB8F0",
  sidebarBg: "#04120F",
  sidebarText: "#F1F4EC",
  sidebarMuted: "#9EC0B1",
  sidebarBorder: "#183B33"
};

export const FONT_STACKS = {
  sans: "system-ui, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",
  display: "system-ui, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",
  editorial: "Georgia, 'Times New Roman', Times, serif",
  mono: "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', monospace"
} as const;
