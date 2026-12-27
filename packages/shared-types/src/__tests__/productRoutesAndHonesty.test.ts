import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";

const REPO_ROOT = path.resolve(__dirname, "../../../..");

function readRepoFile(rel: string): string {
  return fs.readFileSync(path.join(REPO_ROOT, rel), "utf-8");
}

function collectSourceFiles(relDir: string): string[] {
  const root = path.join(REPO_ROOT, relDir);
  if (!fs.existsSync(root)) return [];
  const results: string[] = [];
  for (const entry of fs.readdirSync(root, { withFileTypes: true })) {
    if (entry.name === "node_modules" || entry.name === ".next" || entry.name === "__tests__") {
      continue;
    }
    const full = path.join(root, entry.name);
    if (entry.isDirectory()) {
      results.push(...collectSourceFiles(path.relative(REPO_ROOT, full)));
    } else if (/\.(ts|tsx|js|mjs)$/.test(entry.name)) {
      results.push(path.relative(REPO_ROOT, full));
    }
  }
  return results;
}

describe("Phase 27 product routes, honesty copy, SW cache safety & secret isolation", () => {
  it("contains all expected core routes across farmer and operations apps (PA-01/PA-02)", () => {
    const expectedRoutes = [
      "apps/farmer-web/src/app/page.tsx",
      "apps/farmer-web/src/app/farms/page.tsx",
      "apps/farmer-web/src/app/scan/page.tsx",
      "apps/farmer-web/src/app/advisor/page.tsx",
      "apps/farmer-web/src/app/more/page.tsx",
      "apps/operations-dashboard/src/app/page.tsx",
      "apps/operations-dashboard/src/app/farms/page.tsx",
      "apps/operations-dashboard/src/app/monitoring/page.tsx",
      "apps/operations-dashboard/src/app/reports/page.tsx",
      "apps/operations-dashboard/src/app/surveillance/page.tsx"
    ];
    for (const rel of expectedRoutes) {
      expect(fs.existsSync(path.join(REPO_ROOT, rel)), `Missing route: ${rel}`).toBe(true);
    }
  });

  it("removed stale Phase 2/5/6/7/8/12 placeholder copy across all four apps", () => {
    const appFiles = [
      ...collectSourceFiles("apps/farmer-web/src/app"),
      ...collectSourceFiles("apps/operations-dashboard/src/app"),
      ...collectSourceFiles("apps/institutional-console/src/app"),
      ...collectSourceFiles("apps/research-workspace/src/app")
    ];
    const stalePatterns = [
      "FastAPI backend implementation starts in Phase 2",
      "connect in Phase 6",
      "Phase 7 Open-Meteo",
      "Phase 8 Sentinel-2",
      "connects in Phase 12",
      "Export (Phase 12)",
      "Phase 1 preview",
      "Phase 8 &amp; Phase 12",
      "Phase 8–12 data pipelines",
      "Phase 5 pending",
      "Phase 5 training pipelines"
    ];
    for (const rel of appFiles) {
      const content = readRepoFile(rel);
      for (const pat of stalePatterns) {
        expect(content, `Stale text "${pat}" found in ${rel}`).not.toContain(pat);
      }
    }
  });

  it("verifies actual shared GeobalApiClient adoption in farmer and operations apps (P28-REC-06)", () => {
    const offlineProvider = readRepoFile("apps/farmer-web/src/components/OfflineProvider.tsx");
    const opsOverview = readRepoFile("apps/operations-dashboard/src/app/page.tsx");
    const opsSurv = readRepoFile("apps/operations-dashboard/src/app/surveillance/page.tsx");
    expect(offlineProvider).toContain("GeobalApiClient");
    expect(offlineProvider).toContain("InMemorySessionStore");
    expect(opsOverview).toContain("GeobalApiClient");
    expect(opsOverview).toContain("listReviewQueue");
    expect(opsSurv).toContain("GeobalApiClient");
    expect(opsSurv).toContain("reviewDiagnosis");
  });

  it("prevents Service Worker from caching authenticated or general /api/ responses (NET-08/P28-SEC-03)", () => {
    const sw = readRepoFile("apps/farmer-web/public/sw.js");
    expect(sw).toContain('req.headers.has("authorization")');
    expect(sw).toContain('url.pathname.startsWith("/api/")');
    expect(sw).toContain('url.pathname.startsWith("/api/v1/auth/")');
    expect(sw).toContain("OFFLINE_LIVE_DATA_UNAVAILABLE");
    expect(sw).toContain("geobal-farmer-shell-v2");
    expect(sw).toContain("geobal-farmer-kb-v2");
    expect(sw).toContain("key.startsWith(CACHE_PREFIX)");
    expect(sw).toContain("isCacheablePublicResponse");
    expect(sw).toContain("no-store");
    expect(sw).toContain("GEOBAL_LOGOUT");
  });

  it("exposes zero CropVision internal service credentials or localStorage token writes in frontend", () => {
    const allFrontend = [
      ...collectSourceFiles("apps/farmer-web/src"),
      ...collectSourceFiles("apps/operations-dashboard/src"),
      ...collectSourceFiles("packages/shared-types/src")
    ];
    for (const rel of allFrontend) {
      const content = readRepoFile(rel);
      expect(content, `Internal token leak in ${rel}`).not.toContain("X-CropVision-Service-Token");
      expect(content, `Internal token leak in ${rel}`).not.toContain("CROPVISION_SERVICE_TOKEN");
      expect(content, `localStorage access_token write in ${rel}`).not.toMatch(
        /localStorage\.setItem\([^)]*token/i
      );
      expect(content, `sessionStorage access_token write in ${rel}`).not.toMatch(
        /sessionStorage\.setItem\([^)]*token/i
      );
    }
  });
});
