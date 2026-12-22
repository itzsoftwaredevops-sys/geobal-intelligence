import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import path from "node:path";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@geobal/shared-types": path.resolve(__dirname, "packages/shared-types/src"),
      "@geobal/design-system": path.resolve(__dirname, "packages/design-system/src"),
      "@geobal/localization": path.resolve(__dirname, "packages/localization/src"),
      "@geobal/ui": path.resolve(__dirname, "packages/ui/src"),
      "@": path.resolve(__dirname, "apps/farmer-web/src")
    }
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./vitest.setup.ts"],
    include: [
      "packages/**/__tests__/*.test.{ts,tsx}",
      "apps/farmer-web/src/**/__tests__/*.test.{ts,tsx}"
    ]
  }
});
