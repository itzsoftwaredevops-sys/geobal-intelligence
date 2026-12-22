import preset from "@geobal/design-system/tailwind-preset";

/** @type {import('tailwindcss').Config} */
const config = {
  presets: [preset],
  content: [
    "./src/**/*.{ts,tsx}",
    "../../packages/ui/src/**/*.{ts,tsx}"
  ]
};

export default config;
