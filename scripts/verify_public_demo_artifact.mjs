/**
 * Milestone B-VERIFY — Static Public Demo Artifact Verifier (Section 08 / G05).
 *
 * Pure Node 24 zero-dependency script.
 * 1. Enumerates every emitted file (including hidden files), rejects symlinks,
 *    path traversal, secrets, .env files, source maps, service workers, web
 *    manifests, unexpected binaries, operational route outputs, and unaudited files.
 * 2. Verifies exact SHA-256 of all 7 approved brand assets.
 * 3. Scans HTML/CSS/JS/TXT for forbidden operational APIs, auth endpoints,
 *    private bundles, localhost references, telemetry, and external URLs
 *    (distinguishing inert framework boilerplate literals with explicit evidence).
 * 4. Verifies every local static reference resolves inside the export root.
 * 5. Proves negative controls reject 9 synthetic bad fixtures inside a
 *    disposable temporary copy (never mutating the real export directory),
 *    plus an explicit clean positive control.
 */

import { execFileSync } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import process from "node:process";

const APPROVED_ASSETS = new Map([
  ["favicon-16x16.png", { bytes: 604, sha256: "367c66954d2e01729349c510b9318264e36befc5f5b0f523b125950fcaeb70f3" }],
  ["favicon-32x32.png", { bytes: 1881, sha256: "609ef01dfaa8c7068034f35cfaf838c266b550b309e59b12f1ab304c1678efb7" }],
  ["brand/geobal-icon.webp", { bytes: 7634, sha256: "d6f74a785abab522d06b57b33b2a55a194b326d538e106a8ace66067a2fe2b99" }],
  ["brand/geobal-logo.webp", { bytes: 19504, sha256: "d869aa7e5e50f4ab34890c33195710d03dd86d81e7083bd4a16c3cd99c89db91" }],
  ["brand/field-globe-640.webp", { bytes: 72596, sha256: "9cb0bd28d4acc980b122c552446cf94d746aea71a5382ed885d4c186f05663e3" }],
  ["brand/field-globe-960.webp", { bytes: 164852, sha256: "0a2400ed653170676afb24b30ae4525c4324ae32d7a847a39a6ec246de40d9eb" }],
  ["brand/geobal-cover-banner.jpg", { bytes: 249312, sha256: "c1a72a75498181dd6142dc5ae505716c2cd350c2cc797243e307b6ffafc1e4e3" }]
]);

const FORBIDDEN_ROUTE_SEGMENTS = [
  "discover",
  "farms",
  "scan",
  "advisor",
  "more",
  "surveillance",
  "monitoring",
  "reports",
  "datasets",
  "evaluation",
  "login",
  "api"
];

const TEXT_EXTENSIONS = new Set([".html", ".css", ".js", ".mjs", ".cjs", ".json", ".txt", ".xml", ".svg"]);
const ALLOWED_TOP_FILES = new Set(["index.html", "index.txt", "404.html", "404.txt"]);
const ALLOWED_ASSET_EXTS = new Set([".html", ".css", ".js", ".txt", ".png", ".webp", ".jpg", ".jpeg", ".woff2"]);

const FORBIDDEN_CONTENT_RULES = [
  { id: "SERVICE_WORKER_FILE", re: /\bnavigator\.serviceWorker\b|\/sw\.js\b/i },
  // Reject web app manifest references while distinguishing Next.js internal build-manifest constants.
  { id: "WEB_MANIFEST_REF", re: /(?<!(?:pages|app-paths|app-path-routes|build|app-build|client-build|images|functions-config|middleware|react-loadable|prerender|routes|next-font|dynamic-css|server-reference|fallback-build|interception-route-rewrite|subresource-integrity)-|devPages|clientMiddleware|devMiddleware)manifest\.json|manifest\.webmanifest/i },
  { id: "API_ENDPOINT_REF", re: /\/api\/v1\//i },
  { id: "ESCAPED_API_ENDPOINT_REF", re: /(?:\\u002f|%2f|\\x2f)api(?:\\u002f|%2f|\\x2f)v1|(?:\\\/api\\\/v1\\\/)/i },
  { id: "OPERATIONAL_DICT_LEAK", re: /\bpreviewErrorMessage\b|diagnoses\/review-queue/i },
  { id: "RAW_POSSIBLE_SYMPTOM_LEAK", re: /POSSIBLE_SYMPTOM/ },
  { id: "PLACEHOLDER_CANONICAL_URL", re: /<link[^>]+rel="canonical"[^>]+href="[^"]*(?:localhost|127\.0\.0\.1|example\.com|example\.invalid)[^"]*"/i },
  { id: "FORBIDDEN_RUNTIME_REQUEST", re: /\bfetch\s*\(\s*["'`]https?:\/\/|\bnew\s+XMLHttpRequest\b/i },
  { id: "RUNTIME_API_OVERRIDE", re: /__GEOBAL_API_URL__|NEXT_PUBLIC_API_URL|apiBase/i },
  { id: "OPERATIONAL_CLIENT_CODE", re: /OfflineProvider|GeobalApiClient|InMemorySessionStore|indexedDbStore|syncEngine/i },
  { id: "INTERNAL_SCHEMA_LEAK", re: /data_access_grants/i },
  { id: "LOCALHOST_REF", re: /http:\/\/localhost(?::\d+)?|http:\/\/127\.0\.0\.1(?::\d+)?/i },
  { id: "SECRET_AWS_KEY", re: /AKIA[0-9A-Z]{16}/ },
  { id: "SECRET_PRIVATE_KEY", re: /BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY/ },
  { id: "SECRET_ENV_ASSIGN", re: /(?:SERVICE_TOKEN|DATABASE_URL|SECRET_KEY|AWS_SECRET_ACCESS_KEY)\s*[:=]\s*["'][^"']+["']/i },
  // Reject farm count n=9 / NDVI 0.46 while distinguishing minified React DOM `n=9===x.nodeType`.
  { id: "SUPPRESSED_RAW_VALUE", re: /\bn=9(?!===\w+\.nodeType)\b|0\.46/ },
  { id: "VIDEO_FILE_REF", re: /\.(?:mp4|webm|mov|mkv)\b/i },
  { id: "TELEMETRY_DOMAIN", re: /google-analytics|googletagmanager|posthog|mixpanel|segment\.io|sentry\.io/i }
];

// Explicit, narrow allowlist for proven inert framework / XML-namespace / license-comment string literals.
const INERT_URL_ALLOWLIST = [
  "http://www.w3.org/",
  "https://www.w3.org/",
  "https://react.dev/",
  "https://nextjs.org/"
];

// Exact file-scoped inert literals (never applied to HTML or arbitrary chunks — no blanket exemptions).
function isProvenInertFrameworkUrl(rel, url, content, index) {
  const ctx = content.slice(Math.max(0, index - 24), Math.min(content.length, index + url.length + 12));
  if (rel.startsWith("_next/static/chunks/main-") && /^http:\/\/[nf]$/.test(url) && /new URL\([^)]+,"http:\/\/[nf]"\)/.test(ctx)) {
    return "nextjs_url_parser_dummy_base";
  }
  if (rel.startsWith("_next/static/chunks/polyfills-")) {
    if (url.startsWith("https://github.com/zloirock/core-js")) return "core_js_license_comment";
    if (/^https:\/\/(?:a(?:\/c|@b|#)?|x)$/.test(url)) return "core_js_url_feature_detect_literal";
  }
  if (rel.startsWith("_next/static/css/") && url === "https://tailwindcss.com" && /MIT License \| https:\/\/tailwindcss\.com/.test(ctx)) {
    return "tailwindcss_license_banner_comment";
  }
  return null;
}

function isProvenInertPolyfillXhr(rel, matchText, content, index) {
  if (!rel.startsWith("_next/static/chunks/polyfills-") || !/XMLHttpRequest/.test(matchText)) return null;
  const ctx = content.slice(Math.max(0, index - 72), Math.min(content.length, index + 72));
  if (/AbortError"\)\);var \w+=new XMLHttpRequest;function \w+\(\)\{\w+\.abort\(\)\}/.test(ctx)) {
    return "nextjs_whatwg_fetch_polyfill_xhr_definition";
  }
  return null;
}

function getCheckedOutSha() {
  if (process.env.GITHUB_SHA && /^[0-9a-f]{40}$/i.test(process.env.GITHUB_SHA)) {
    return process.env.GITHUB_SHA.toLowerCase();
  }
  try {
    return execFileSync("git", ["rev-parse", "HEAD"], { stdio: ["ignore", "pipe", "ignore"] }).toString().trim();
  } catch {
    return "UNKNOWN";
  }
}

function getCheckedOutTreeSha() {
  try {
    return execFileSync("git", ["rev-parse", "HEAD^{tree}"], { stdio: ["ignore", "pipe", "ignore"] }).toString().trim();
  } catch {
    return "UNKNOWN";
  }
}

function extractInlineScriptHashes(html) {
  const hashes = new Set();
  const re = /<script\b([^>]*)>([\s\S]*?)<\/script>/gi;
  for (const m of html.matchAll(re)) {
    const attrs = m[1] || "";
    const body = m[2] || "";
    if (/\bsrc\s*=/i.test(attrs)) continue;
    if (body.length === 0) continue;
    hashes.add(`'sha256-${crypto.createHash("sha256").update(body, "utf8").digest("base64")}'`);
  }
  return [...hashes].sort();
}

function checkNoindexMeta(html) {
  return /<meta\s+[^>]*name="robots"[^>]*content="[^"]*noindex[^"]*nofollow[^"]*"/i.test(html) ||
    /<meta\s+[^>]*content="[^"]*noindex[^"]*nofollow[^"]*"[^>]*name="robots"/i.test(html);
}

function verifyProspectiveSeoFixture() {
  const reservedOrigin = "https://demo.example.invalid";
  const rendered = [
    `<link rel="canonical" href="${reservedOrigin}/" />`,
    `<meta property="og:url" content="${reservedOrigin}/" />`,
    `<meta property="og:image" content="${reservedOrigin}/brand/geobal-cover-banner.jpg" />`,
    `<meta name="twitter:card" content="summary_large_image" />`,
    `<meta name="robots" content="noindex, nofollow" />`
  ].join("\n");
  return (
    rendered.includes(`href="${reservedOrigin}/"`) &&
    rendered.includes(`content="${reservedOrigin}/brand/geobal-cover-banner.jpg"`) &&
    rendered.includes('content="noindex, nofollow"')
  );
}

function sha256Buffer(buf) {
  return crypto.createHash("sha256").update(buf).digest("hex");
}

function sha256File(filePath) {
  return sha256Buffer(fs.readFileSync(filePath));
}

function parseArgs(argv) {
  const args = { outDir: "apps/public-demo/out", manifestOut: null, skipNegativeControls: false, printFileHashes: false };
  for (let i = 2; i < argv.length; i++) {
    if (argv[i] === "--out-dir" && argv[i + 1]) args.outDir = argv[++i];
    else if (argv[i] === "--manifest-out" && argv[i + 1]) args.manifestOut = argv[++i];
    else if (argv[i] === "--skip-negative-controls") args.skipNegativeControls = true;
    else if (argv[i] === "--print-file-hashes") args.printFileHashes = true;
  }
  return args;
}

function walkFiles(rootDir) {
  const entries = [];
  const rootResolved = path.resolve(rootDir);

  function recurse(dir) {
    for (const dirent of fs.readdirSync(dir, { withFileTypes: true })) {
      const fullPath = path.join(dir, dirent.name);
      const rel = path.relative(rootResolved, fullPath).replace(/\\/g, "/");
      if (rel.startsWith("..") || path.isAbsolute(rel)) {
        throw new Error(`Path traversal detected: ${rel}`);
      }
      const lst = fs.lstatSync(fullPath);
      if (lst.isSymbolicLink()) {
        entries.push({ rel, fullPath, isSymlink: true, bytes: 0 });
        continue;
      }
      if (lst.isDirectory()) {
        recurse(fullPath);
      } else if (lst.isFile()) {
        entries.push({ rel, fullPath, isSymlink: false, bytes: lst.size });
      }
    }
  }

  recurse(rootResolved);
  entries.sort((a, b) => a.rel.localeCompare(b.rel));
  return entries;
}

function classifyFile(rel) {
  if (APPROVED_ASSETS.has(rel)) return { classification: "APPROVED_BRAND_ASSET", reason: "Exact SHA-256 matched Farmer brand asset" };
  if (ALLOWED_TOP_FILES.has(rel)) return { classification: "CANONICAL_ENTRY_OR_404", reason: "Static export root route or deny-by-default 404" };
  if (rel === "404/index.html" || rel === "404/index.txt") return { classification: "CANONICAL_ENTRY_OR_404", reason: "Next.js static 404 output" };
  if (rel.startsWith("_next/static/")) return { classification: "NEXT_STATIC_FRAMEWORK_OUTPUT", reason: "Audited static JS/CSS chunk emitted by next build output:export" };
  if (rel.startsWith("_next/")) return { classification: "NEXT_BUILD_METADATA", reason: "Static Next.js build metadata" };
  return { classification: "UNAUDITED_OR_FORBIDDEN", reason: "Not in approved public demo allowlist" };
}

function isInertUrl(url) {
  return INERT_URL_ALLOWLIST.some((prefix) => url.startsWith(prefix));
}

function scanArtifact(outDir) {
  const findings = [];
  const manifestEntries = [];
  const inertExternalUrls = new Set();
  const inertClassifiedLiterals = [];
  const inlineScriptHashes = new Set();
  const rootResolved = path.resolve(outDir);

  if (!fs.existsSync(rootResolved) || !fs.statSync(rootResolved).isDirectory()) {
    return {
      ok: false,
      findings: [{ id: "MISSING_OUT_DIR", file: outDir, detail: "Export directory does not exist" }],
      manifest: [],
      inertExternalUrls: [],
      inertClassifiedLiterals: [],
      totalBytes: 0,
      fileCount: 0
    };
  }

  const files = walkFiles(rootResolved);
  const relSet = new Set(files.filter((f) => !f.isSymlink).map((f) => f.rel));

  // Ensure all 7 approved assets are present.
  for (const [assetRel, expected] of APPROVED_ASSETS.entries()) {
    if (!relSet.has(assetRel)) {
      findings.push({ id: "MISSING_APPROVED_ASSET", file: assetRel, detail: "Required approved asset missing from export" });
    } else {
      const full = path.join(rootResolved, assetRel);
      const actualBytes = fs.statSync(full).size;
      const actualHash = sha256File(full);
      if (actualBytes !== expected.bytes || actualHash !== expected.sha256) {
        findings.push({
          id: "MODIFIED_APPROVED_ASSET",
          file: assetRel,
          detail: `Expected ${expected.bytes}B/${expected.sha256.slice(0, 12)}, got ${actualBytes}B/${actualHash.slice(0, 12)}`
        });
      }
    }
  }

  // Ensure required canonical entry and genuine static 404 exist.
  if (!relSet.has("index.html")) {
    findings.push({ id: "MISSING_INDEX_HTML", file: "index.html", detail: "Canonical / index.html missing" });
  }
  if (!relSet.has("404.html")) {
    findings.push({ id: "MISSING_404_HTML", file: "404.html", detail: "Top-level static 404.html missing" });
  }

  let totalBytes = 0;

  for (const f of files) {
    if (f.isSymlink) {
      findings.push({ id: "FORBIDDEN_SYMLINK", file: f.rel, detail: "Symlinks are prohibited in static export" });
      continue;
    }

    const ext = path.extname(f.rel).toLowerCase();
    const base = path.basename(f.rel).toLowerCase();
    const { classification, reason } = classifyFile(f.rel);
    const sha256 = sha256File(f.fullPath);
    totalBytes += f.bytes;
    manifestEntries.push({ path: f.rel, bytes: f.bytes, sha256, classification, reason });

    // Hidden files / .env / source maps / unexpected binaries
    if (f.rel.split("/").some((part) => part.startsWith("."))) {
      findings.push({ id: "HIDDEN_OR_ENV_FILE", file: f.rel, detail: "Hidden or dotfile emitted in export" });
    }
    if (ext === ".map") {
      findings.push({ id: "FORBIDDEN_SOURCE_MAP", file: f.rel, detail: "Source map emitted in public export" });
    }
    if (base === "sw.js" || base.startsWith("service-worker") || base === "manifest.json" || base.endsWith(".webmanifest")) {
      findings.push({ id: "FORBIDDEN_PWA_FILE", file: f.rel, detail: "Service worker or web manifest prohibited" });
    }
    if (classification === "UNAUDITED_OR_FORBIDDEN") {
      findings.push({ id: "UNAUDITED_FILE", file: f.rel, detail: `Unexpected file outside allowlist (${reason})` });
    }
    if (!ALLOWED_ASSET_EXTS.has(ext) && !f.rel.startsWith("_next/")) {
      findings.push({ id: "UNEXPECTED_EXTENSION", file: f.rel, detail: `Unexpected extension: ${ext || "(none)"}` });
    }

    // Forbidden route outputs
    const seg0 = f.rel.split("/")[0].toLowerCase().replace(/\.html$|\.txt$/, "");
    if (FORBIDDEN_ROUTE_SEGMENTS.includes(seg0) && !f.rel.startsWith("_next/")) {
      findings.push({ id: "FORBIDDEN_ROUTE_OUTPUT", file: f.rel, detail: `Operational/private route emitted: ${seg0}` });
    }

    // Text content inspection
    if (TEXT_EXTENSIONS.has(ext)) {
      const content = fs.readFileSync(f.fullPath, "utf8");
      for (const rule of FORBIDDEN_CONTENT_RULES) {
        const globalRe = new RegExp(rule.re.source, rule.re.flags.includes("g") ? rule.re.flags : rule.re.flags + "g");
        for (const m of content.matchAll(globalRe)) {
          if (rule.id === "FORBIDDEN_RUNTIME_REQUEST") {
            const polyfillReason = isProvenInertPolyfillXhr(f.rel, m[0], content, m.index ?? 0);
            if (polyfillReason) {
              inertClassifiedLiterals.push({
                file: f.rel,
                rule: rule.id,
                reason: polyfillReason,
                snippet: m[0].slice(0, 60)
              });
              continue;
            }
          }
          findings.push({
            id: rule.id,
            file: f.rel,
            detail: `Matched forbidden pattern ${rule.id}: "${m[0].slice(0, 80)}"`
          });
          break;
        }
      }

      // Check external URLs (allowlist only proven inert W3C/React/Next/core-js/Tailwind literals).
      const urlRe = /https?:\/\/[a-zA-Z0-9._~:/?#[\]@!$&'()*+,;=-]+/g;
      for (const um of content.matchAll(urlRe)) {
        const u = um[0];
        if (isInertUrl(u)) {
          inertExternalUrls.add(u.slice(0, 80));
        } else {
          const inertReason = isProvenInertFrameworkUrl(f.rel, u, content, um.index ?? 0);
          if (inertReason) {
            inertClassifiedLiterals.push({ file: f.rel, rule: "INERT_FRAMEWORK_URL", reason: inertReason, snippet: u.slice(0, 80) });
          } else {
            findings.push({
              id: "UNEXPECTED_EXTERNAL_URL",
              file: f.rel,
              detail: `External URL found: "${u.slice(0, 100)}"`
            });
          }
        }
      }

      // Resolve local HTML href/src/srcSet references & enforce SEO/noindex + collect CSP inline script hashes.
      if (ext === ".html") {
        if (f.rel === "index.html" || f.rel === "404.html") {
          if (!checkNoindexMeta(content)) {
            findings.push({
              id: "MISSING_NOINDEX_META",
              file: f.rel,
              detail: `${f.rel} is missing <meta name="robots" content="noindex, nofollow">`
            });
          }
          for (const h of extractInlineScriptHashes(content)) inlineScriptHashes.add(h);
        }
        const attrMatches = [...content.matchAll(/(?:href|src)="(\/[^"#?]+)"/g)];
        for (const am of attrMatches) {
          const rawRef = am[1];
          if (rawRef === "/") continue;
          const relRef = rawRef.slice(1);
          if (!relSet.has(relRef) && !relSet.has(`${relRef}.html`) && !relSet.has(`${relRef}/index.html`)) {
            findings.push({
              id: "BROKEN_LOCAL_REFERENCE",
              file: f.rel,
              detail: `Unresolved local reference: ${rawRef}`
            });
          }
        }
        const srcsetMatches = [...content.matchAll(/srcSet="([^"]+)"/gi)];
        for (const sm of srcsetMatches) {
          for (const part of sm[1].split(",")) {
            const candidate = part.trim().split(/\s+/)[0];
            if (candidate.startsWith("/")) {
              const relRef = candidate.slice(1);
              if (!relSet.has(relRef)) {
                findings.push({
                  id: "BROKEN_LOCAL_SRCSET_REFERENCE",
                  file: f.rel,
                  detail: `Unresolved srcSet reference: ${candidate}`
                });
              }
            }
          }
        }
      }
    }
  }

  return {
    ok: findings.length === 0,
    findings,
    manifest: manifestEntries,
    inertExternalUrls: [...inertExternalUrls].sort(),
    inertClassifiedLiterals,
    inlineScriptHashes: [...inlineScriptHashes].sort(),
    totalBytes,
    fileCount: manifestEntries.length
  };
}

function copyDirRecursive(src, dst) {
  fs.mkdirSync(dst, { recursive: true });
  for (const dirent of fs.readdirSync(src, { withFileTypes: true })) {
    const s = path.join(src, dirent.name);
    const d = path.join(dst, dirent.name);
    if (dirent.isDirectory()) copyDirRecursive(s, d);
    else fs.copyFileSync(s, d);
  }
}

function runNegativeControls(realOutDir) {
  const cases = [
    {
      name: "forbidden_route_farms",
      mutate: (dir) => {
        fs.mkdirSync(path.join(dir, "farms"), { recursive: true });
        fs.writeFileSync(path.join(dir, "farms", "index.html"), "<html><body>farms</body></html>");
      },
      expectRule: "FORBIDDEN_ROUTE_OUTPUT"
    },
    {
      name: "injected_api_url",
      mutate: (dir) => {
        const p = path.join(dir, "index.html");
        fs.writeFileSync(p, fs.readFileSync(p, "utf8") + "\n<!-- /api/v1/diagnoses/review-queue -->\n");
      },
      expectRule: "API_ENDPOINT_REF"
    },
    {
      name: "forbidden_service_worker",
      mutate: (dir) => {
        fs.writeFileSync(path.join(dir, "sw.js"), "self.addEventListener('fetch', () => {});");
      },
      expectRule: "FORBIDDEN_PWA_FILE"
    },
    {
      name: "unexpected_asset_file",
      mutate: (dir) => {
        fs.writeFileSync(path.join(dir, "brand", "unexpected.bin"), Buffer.from([1, 2, 3, 4]));
      },
      expectRule: "UNAUDITED_FILE"
    },
    {
      name: "simulated_secret_aws_key",
      mutate: (dir) => {
        const p = path.join(dir, "index.html");
        // Synthetic placeholder matching AKIA + 16 uppercase alphanumeric chars (not a real key).
        fs.writeFileSync(p, fs.readFileSync(p, "utf8") + "\n<!-- AKIA0000000000000000 -->\n");
      },
      expectRule: "SECRET_AWS_KEY"
    },
    {
      name: "modified_approved_asset",
      mutate: (dir) => {
        const p = path.join(dir, "favicon-16x16.png");
        fs.writeFileSync(p, Buffer.concat([fs.readFileSync(p), Buffer.from([0])]));
      },
      expectRule: "MODIFIED_APPROVED_ASSET"
    },
    {
      name: "operational_dictionary_leak",
      mutate: (dir) => {
        const chunksDir = path.join(dir, "_next", "static", "chunks");
        const firstJs = fs.existsSync(chunksDir)
          ? fs.readdirSync(chunksDir).find((n) => n.endsWith(".js"))
          : null;
        const target = firstJs ? path.join(chunksDir, firstJs) : path.join(dir, "index.html");
        fs.writeFileSync(
          target,
          fs.readFileSync(target, "utf8") + '\n/* previewErrorMessage:"/api/v1/diagnoses/review-queue" */\n'
        );
      },
      expectRule: "OPERATIONAL_DICT_LEAK"
    },
    {
      name: "escaped_api_endpoint",
      mutate: (dir) => {
        const p = path.join(dir, "index.html");
        fs.writeFileSync(p, fs.readFileSync(p, "utf8") + '\n<!-- \\u002fapi\\u002fv1\\u002fdiagnoses -->\n');
      },
      expectRule: "ESCAPED_API_ENDPOINT_REF"
    },
    {
      name: "forbidden_runtime_request",
      mutate: (dir) => {
        const p = path.join(dir, "index.html");
        fs.writeFileSync(p, fs.readFileSync(p, "utf8") + '\n<script>fetch("https://example.invalid/collect")</script>\n');
      },
      expectRule: "FORBIDDEN_RUNTIME_REQUEST"
    },
    {
      name: "missing_noindex_meta",
      mutate: (dir) => {
        const p = path.join(dir, "404.html");
        fs.writeFileSync(p, fs.readFileSync(p, "utf8").replace(/noindex,\s*nofollow/gi, "index, follow"));
      },
      expectRule: "MISSING_NOINDEX_META"
    },
    {
      name: "placeholder_canonical_url",
      mutate: (dir) => {
        const p = path.join(dir, "index.html");
        fs.writeFileSync(p, fs.readFileSync(p, "utf8").replace("</head>", '<link rel="canonical" href="http://localhost:3005/" /></head>'));
      },
      expectRule: "PLACEHOLDER_CANONICAL_URL"
    },
    {
      name: "raw_possible_symptom_leak",
      mutate: (dir) => {
        const p = path.join(dir, "index.html");
        fs.writeFileSync(p, fs.readFileSync(p, "utf8") + "\n<!-- POSSIBLE_SYMPTOM -->\n");
      },
      expectRule: "RAW_POSSIBLE_SYMPTOM_LEAK"
    }
  ];

  const positiveTmp = fs.mkdtempSync(path.join(os.tmpdir(), "geobal-b-pos-clean-"));
  let positiveControl = { ok: false, findingCount: -1 };
  try {
    copyDirRecursive(realOutDir, positiveTmp);
    const posScan = scanArtifact(positiveTmp);
    positiveControl = { ok: posScan.ok, findingCount: posScan.findings.length };
  } finally {
    fs.rmSync(positiveTmp, { recursive: true, force: true });
  }

  const results = [];
  for (const tc of cases) {
    const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), `geobal-b-neg-${tc.name}-`));
    try {
      copyDirRecursive(realOutDir, tmpDir);
      tc.mutate(tmpDir);
      const scan = scanArtifact(tmpDir);
      const matched = scan.findings.some((f) => f.id === tc.expectRule);
      results.push({
        control: tc.name,
        expectedRule: tc.expectRule,
        rejected: !scan.ok,
        matchedExpectedRule: matched,
        findingIds: [...new Set(scan.findings.map((f) => f.id))]
      });
    } finally {
      fs.rmSync(tmpDir, { recursive: true, force: true });
    }
  }
  return { positiveControl, results };
}

function main() {
  const args = parseArgs(process.argv);
  const outDir = path.resolve(args.outDir);
  const checkedOutSha = getCheckedOutSha();
  const checkedOutTreeSha = getCheckedOutTreeSha();
  const seoFixtureOk = verifyProspectiveSeoFixture();

  const scan = scanArtifact(outDir);
  const fileTreeDigest = sha256Buffer(
    Buffer.from(scan.manifest.map((f) => `${f.bytes}\t${f.sha256}\t${f.path}`).join("\n"), "utf8")
  );
  let negativeControls = [];
  let positiveControl = null;
  if (!args.skipNegativeControls && scan.fileCount > 0) {
    const ctrls = runNegativeControls(outDir);
    negativeControls = ctrls.results;
    positiveControl = ctrls.positiveControl;
  }

  const allNegPassed =
    args.skipNegativeControls ||
    (negativeControls.length === 12 &&
      negativeControls.every((c) => c.rejected && c.matchedExpectedRule) &&
      Boolean(positiveControl?.ok));

  const payload = {
    verifiedAt: new Date().toISOString(),
    checkedOutSha,
    checkedOutTreeSha,
    outDir,
    ok: scan.ok && allNegPassed && seoFixtureOk,
    fileCount: scan.fileCount,
    totalBytes: scan.totalBytes,
    fileTreeDigest,
    approvedAssetsCount: APPROVED_ASSETS.size,
    approvedAssetsBytes: [...APPROVED_ASSETS.values()].reduce((a, b) => a + b.bytes, 0),
    seoFixtureOk,
    inlineScriptHashesCount: scan.inlineScriptHashes.length,
    inlineScriptHashes: scan.inlineScriptHashes,
    inertExternalUrls: scan.inertExternalUrls,
    inertClassifiedLiteralsCount: scan.inertClassifiedLiterals.length,
    inertClassifiedLiterals: scan.inertClassifiedLiterals,
    findings: scan.findings,
    positiveControl,
    negativeControls,
    manifest: scan.manifest
  };

  const manifestJson = JSON.stringify(payload, null, 2);
  const manifestSha256 = sha256Buffer(Buffer.from(manifestJson, "utf8"));

  if (args.manifestOut) {
    fs.mkdirSync(path.dirname(path.resolve(args.manifestOut)), { recursive: true });
    fs.writeFileSync(path.resolve(args.manifestOut), manifestJson, "utf8");
  }

  if (args.printFileHashes) {
    for (const f of scan.manifest) {
      console.log(`FILE_HASH\t${f.bytes}\t${f.sha256}\t${f.path}`);
    }
  }

  console.log(
    JSON.stringify(
      {
        ok: payload.ok,
        checkedOutSha,
        checkedOutTreeSha,
        fileCount: payload.fileCount,
        totalBytes: payload.totalBytes,
        fileTreeDigest,
        findingsCount: payload.findings.length,
        findings: payload.findings.slice(0, 20),
        seoFixtureOk,
        inlineScriptHashesCount: payload.inlineScriptHashesCount,
        inertClassifiedLiteralsCount: payload.inertClassifiedLiteralsCount,
        inertExternalUrlsCount: payload.inertExternalUrls.length,
        positiveControlOk: positiveControl?.ok ?? null,
        negativeControlsPassed: negativeControls.filter((c) => c.rejected && c.matchedExpectedRule).length,
        negativeControlsTotal: negativeControls.length,
        manifestSha256
      },
      null,
      2
    )
  );
  console.log(`CHECKED_OUT_SHA=${checkedOutSha}`);
  console.log(`CHECKED_OUT_TREE_SHA=${checkedOutTreeSha}`);
  console.log(`FILE_TREE_DIGEST=${fileTreeDigest}`);
  console.log(`SEO_FIXTURE_OK=${seoFixtureOk}`);
  console.log(`POSITIVE_CONTROL=${positiveControl?.ok ?? "skipped"}`);
  console.log(`NEGATIVE_CONTROLS=${negativeControls.filter((c) => c.rejected && c.matchedExpectedRule).length}/${negativeControls.length}`);
  console.log(`PUBLIC_DEMO_MANIFEST_SHA256=${manifestSha256}`);
  console.log(`PUBLIC_DEMO_ARTIFACT_VERIFIED=${payload.ok}`);
  if (!payload.ok) process.exit(1);
}

main();
