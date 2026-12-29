import preset from "@geobal/design-system/tailwind-preset";

/** @type {import('tailwindcss').Config} */
const config = {
  presets: [preset],
  content: [
    "./src/**/*.{ts,tsx}",
    "../../packages/ui/src/components/DiscoverExperience.tsx",
    "../../packages/ui/src/components/GeobalLogo.tsx",
    "../../packages/ui/src/components/PublicLanguageSwitcher.tsx",
    "../../packages/ui/src/components/WorkspacePreviews.tsx"
  ]
};

export default config;
