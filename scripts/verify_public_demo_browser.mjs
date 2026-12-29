/**
 * Milestone B-VERIFY — Production Static Demo Browser Verifier & Capture Harness
 * (Sections 09 & 10: D01–D06 + Production Visual Evidence).
 *
 * Pure Node 24 zero-dependency script using built-in http, fetch, WebSocket,
 * child_process, fs, os, and path.
 *
 * - Serves ONLY the static export directory on 127.0.0.1 with strict path
 *   canonicalization, NO SPA fallback, NO directory listing, and real HTTP 404.
 * - Uses temporary task-owned headless Chrome profiles via CDP.
 * - Tests D01–D06 including clean profile, returning profile, prior Farmer PWA
 *   cross-origin isolation control, genuine keyboard semantics, reduced motion,
 *   5 locales x 3 widths + English x 3 extra widths, and captures PNGs + an
 *   HTML-rendered index contact sheet PNG.
 * - Captures Farmer /discover compatibility screenshot from built apps/farmer-web.
 */

import { execFileSync, spawn } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import process from "node:process";

const REPO_ROOT = process.cwd();
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const MIME_TYPES = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".txt": "text/plain; charset=utf-8",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".webp": "image/webp",
  ".svg": "image/svg+xml",
  ".woff2": "font/woff2",
  ".ico": "image/x-icon"
};

function findBrowserExecutable() {
  for (const bin of [
    process.env.CHROME_BIN,
    "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
    "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
    "C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe",
    "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser"
  ].filter(Boolean)) {
    if (fs.existsSync(bin)) return bin;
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

function buildStrictCspHeader(root) {
  const hashes = new Set();
  for (const name of ["index.html", "404.html"]) {
    const p = path.join(root, name);
    if (!fs.existsSync(p)) continue;
    const html = fs.readFileSync(p, "utf8");
    const re = /<script\b([^>]*)>([\s\S]*?)<\/script>/gi;
    for (const m of html.matchAll(re)) {
      if (/\bsrc\s*=/i.test(m[1] || "")) continue;
      const body = m[2] || "";
      if (body.length === 0) continue;
      hashes.add(`'sha256-${crypto.createHash("sha256").update(body, "utf8").digest("base64")}'`);
    }
  }
  const scriptSrc = ["'self'", ...[...hashes].sort()].join(" ");
  return `default-src 'self'; script-src ${scriptSrc}; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; worker-src 'none'`;
}

function parseArgs(argv) {
  const args = {
    outDir: "apps/public-demo/out",
    shotsDir: null,
    reportOut: null,
    skipFarmerCompat: false,
    ciMode: false
  };
  for (let i = 2; i < argv.length; i++) {
    if (argv[i] === "--out-dir" && argv[i + 1]) args.outDir = argv[++i];
    else if (argv[i] === "--shots-dir" && argv[i + 1]) args.shotsDir = argv[++i];
    else if (argv[i] === "--report-out" && argv[i + 1]) args.reportOut = argv[++i];
    else if (argv[i] === "--skip-farmer-compat") args.skipFarmerCompat = true;
    else if (argv[i] === "--ci-mode") args.ciMode = true;
  }
  return args;
}

/**
 * Strict loopback static server: no SPA fallback, no directory listing,
 * strict traversal denial, real HTTP 404 serving 404.html only.
 */
function createStrictStaticServer(outDir) {
  const root = path.resolve(outDir);
  const notFoundPath = path.join(root, "404.html");
  const cspHeader = buildStrictCspHeader(root);
  const serverHits = [];

  const server = http.createServer((req, res) => {
    const rawUrl = req.url || "/";
    const parsed = new URL(rawUrl, "http://127.0.0.1");
    let pathname;
    try {
      pathname = decodeURIComponent(parsed.pathname);
    } catch {
      res.writeHead(400, { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" });
      res.end("Bad Request");
      return;
    }

    if (pathname.includes("\0") || pathname.includes("\\") || pathname.includes("..")) {
      res.writeHead(400, { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" });
      res.end("Bad Request");
      return;
    }

    const rel = pathname === "/" ? "index.html" : pathname.replace(/^\/+/, "");
    const resolved = path.resolve(root, rel);
    if (!resolved.startsWith(root + path.sep) && resolved !== root) {
      res.writeHead(403, { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" });
      res.end("Forbidden");
      return;
    }

    const isFile = fs.existsSync(resolved) && fs.statSync(resolved).isFile();
    if (!isFile) {
      serverHits.push({ path: pathname, status: 404 });
      const body = fs.existsSync(notFoundPath) ? fs.readFileSync(notFoundPath) : Buffer.from("404 Not Found");
      res.writeHead(404, {
        "Content-Type": "text/html; charset=utf-8",
        "Cache-Control": "no-store",
        "Content-Security-Policy": cspHeader,
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "X-Frame-Options": "DENY",
        "Permissions-Policy": "camera=(), geolocation=(), microphone=()"
      });
      res.end(body);
      return;
    }

    const ext = path.extname(resolved).toLowerCase();
    const data = fs.readFileSync(resolved);
    const cacheHeader = rel.startsWith("_next/static/")
      ? "public, max-age=31536000, immutable"
      : "public, max-age=0, must-revalidate";
    serverHits.push({ path: pathname, status: 200, bytes: data.length });
    res.writeHead(200, {
      "Content-Type": MIME_TYPES[ext] || "application/octet-stream",
      "Cache-Control": cacheHeader,
      "Content-Security-Policy": cspHeader,
      "X-Content-Type-Options": "nosniff",
      "Referrer-Policy": "no-referrer",
      "X-Frame-Options": "DENY",
      "Permissions-Policy": "camera=(), geolocation=(), microphone=()"
    });
    res.end(data);
  });

  return { server, serverHits, cspHeader };
}

class CdpClient {
  constructor(wsUrl, allowedOrigins = []) {
    this.ws = new WebSocket(wsUrl);
    this.id = 1;
    this.pending = new Map();
    this.allowedOrigins = new Set(allowedOrigins);
    this.networkRequests = [];
    this.networkResponses = [];
    this.loadingFinishedBytes = 0;
    this.loadingFinishedCount = 0;
    this.forbiddenEgress = [];
    this.consoleErrors = [];
    this.consoleWarnings = [];
    this.exceptions = [];
  }

  async connect() {
    await new Promise((resolve, reject) => {
      this.ws.addEventListener("open", () => resolve(), { once: true });
      this.ws.addEventListener("error", (e) => reject(e), { once: true });
    });
    this.ws.addEventListener("message", (evt) => {
      const msg = JSON.parse(String(evt.data));
      if (msg.method === "Network.requestWillBeSent" && msg.params?.request) {
        const u = String(msg.params.request.url || "");
        this.networkRequests.push({
          url: u,
          method: String(msg.params.request.method || "GET"),
          type: String(msg.params.type || "Other")
        });
        if (u.startsWith("http://") || u.startsWith("https://")) {
          try {
            const origin = new URL(u).origin;
            if (this.allowedOrigins.size > 0 && !this.allowedOrigins.has(origin)) {
              this.forbiddenEgress.push({ url: u, reason: "disallowed_origin" });
            }
          } catch {
            // ignore malformed
          }
        }
      } else if (msg.method === "Network.responseReceived" && msg.params?.response) {
        const r = msg.params.response;
        this.networkResponses.push({
          url: String(r.url || ""),
          status: Number(r.status || 0),
          fromDiskCache: Boolean(r.fromDiskCache),
          fromServiceWorker: Boolean(r.fromServiceWorker),
          encodedDataLength: Number(r.encodedDataLength || 0)
        });
      } else if (msg.method === "Network.loadingFinished") {
        this.loadingFinishedBytes += Number(msg.params?.encodedDataLength || 0);
        this.loadingFinishedCount += 1;
      } else if (msg.method === "Runtime.consoleAPICalled") {
        const text = (msg.params?.args || [])
          .map((a) => a.value ?? a.description ?? "")
          .join(" ")
          .replace(/\s+/g, " ")
          .trim()
          .slice(0, 300);
        if (msg.params?.type === "error") this.consoleErrors.push(text);
        else if (msg.params?.type === "warning") this.consoleWarnings.push(text);
      } else if (msg.method === "Runtime.exceptionThrown") {
        const desc =
          msg.params?.exceptionDetails?.exception?.description ||
          msg.params?.exceptionDetails?.text ||
          "Uncaught exception";
        this.exceptions.push(String(desc).slice(0, 300));
      } else if (msg.method === "Fetch.requestPaused") {
        const reqId = msg.params?.requestId;
        const u = String(msg.params?.request?.url || "");
        let allowed = true;
        if (u.startsWith("http://") || u.startsWith("https://")) {
          try {
            allowed = this.allowedOrigins.has(new URL(u).origin);
          } catch {
            allowed = false;
          }
        }
        if (allowed) {
          this.send("Fetch.continueRequest", { requestId: reqId }).catch(() => {});
        } else {
          this.forbiddenEgress.push({ url: u, reason: "blocked_by_cdp_fetch" });
          this.send("Fetch.failRequest", { requestId: reqId, errorReason: "BlockedByClient" }).catch(() => {});
        }
      }
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(msg.error.message));
        else resolve(msg.result);
      }
    });
  }

  send(method, params = {}) {
    const id = this.id++;
    this.ws.send(JSON.stringify({ id, method, params }));
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
    });
  }

  async eval(expression) {
    const res = await this.send("Runtime.evaluate", {
      expression,
      awaitPromise: true,
      returnByValue: true
    });
    if (res.exceptionDetails) {
      throw new Error(`JS error: ${res.exceptionDetails.text}`);
    }
    return res.result?.value;
  }

  async waitFor(expression, timeoutMs = 8_000, intervalMs = 100) {
    const deadline = Date.now() + timeoutMs;
    let last = null;
    while (Date.now() < deadline) {
      last = await this.eval(expression);
      if (last) return { ok: true, value: last };
      await sleep(intervalMs);
    }
    return { ok: false, value: last };
  }

  async setViewport(width, height, mobile = false, dpr = 1) {
    await this.send("Emulation.setDeviceMetricsOverride", {
      width,
      height,
      deviceScaleFactor: dpr,
      mobile
    });
    await this.waitFor(`window.innerWidth === ${width} && window.innerHeight === ${height}`, 5_000, 60);
    await this.eval("document.fonts ? document.fonts.ready.then(() => true) : true");
    await sleep(160);
  }

  async dispatchKey(key, code, vk, text = undefined, modifiers = 0) {
    const down = { type: "keyDown", key, code, windowsVirtualKeyCode: vk, nativeVirtualKeyCode: vk, modifiers };
    if (text !== undefined) {
      down.text = text;
      down.unmodifiedText = text;
    }
    await this.send("Input.dispatchKeyEvent", down);
    await this.send("Input.dispatchKeyEvent", {
      type: "keyUp",
      key,
      code,
      windowsVirtualKeyCode: vk,
      nativeVirtualKeyCode: vk,
      modifiers
    });
    await sleep(80);
  }

  async clickCenter(jsElExpr) {
    const pt = await this.eval(`(() => {
      const el = ${jsElExpr};
      if (!el) return null;
      el.scrollIntoView({ block: "center", inline: "nearest" });
      const r = el.getBoundingClientRect();
      return { x: r.left + r.width / 2, y: r.top + r.height / 2, w: r.width, h: r.height };
    })()`);
    if (!pt || pt.w <= 0 || pt.h <= 0) return false;
    await sleep(50);
    await this.send("Input.dispatchMouseEvent", { type: "mouseMoved", x: pt.x, y: pt.y, button: "none" });
    await this.send("Input.dispatchMouseEvent", { type: "mousePressed", x: pt.x, y: pt.y, button: "left", buttons: 1, clickCount: 1 });
    await this.send("Input.dispatchMouseEvent", { type: "mouseReleased", x: pt.x, y: pt.y, button: "left", buttons: 0, clickCount: 1 });
    await sleep(80);
    return true;
  }

  async waitForImagesAndFonts() {
    await this.eval(`(async () => {
      if (document.fonts && document.fonts.ready) await document.fonts.ready;
      const imgs = [...document.querySelectorAll("img")];
      for (const img of imgs) {
        if (img.loading === "lazy") img.loading = "eager";
      }
      await Promise.all(imgs.map(img => img.complete ? Promise.resolve() : new Promise(res => {
        img.addEventListener("load", res, { once: true });
        img.addEventListener("error", res, { once: true });
        setTimeout(res, 4000);
      })));
      await Promise.all(imgs.map(img => (img.decode ? img.decode().catch(() => {}) : Promise.resolve())));
      return true;
    })()`);
    await sleep(140);
  }

  async shot(shotsDir, fileName, { fullPage = false, meta = {} } = {}) {
    await this.waitForImagesAndFonts();
    const info = await this.eval(`(() => ({
      innerWidth: window.innerWidth,
      innerHeight: window.innerHeight,
      scrollWidth: document.documentElement.scrollWidth,
      scrollHeight: document.documentElement.scrollHeight,
      overflowX: document.documentElement.scrollWidth > window.innerWidth + 1,
      dpr: window.devicePixelRatio,
      lang: document.documentElement.lang,
      bg: getComputedStyle(document.body).backgroundColor,
      brokenImages: [...document.querySelectorAll("img")].filter(i => !i.complete || i.naturalWidth === 0).map(i => i.getAttribute("src"))
    }))()`);
    const opts = { format: "png", captureBeyondViewport: fullPage };
    if (fullPage) {
      opts.clip = { x: 0, y: 0, width: info.innerWidth, height: Math.min(info.scrollHeight, 6200), scale: 1 };
    }
    const { data } = await this.send("Page.captureScreenshot", opts);
    if (shotsDir) {
      fs.writeFileSync(path.join(shotsDir, fileName), Buffer.from(data, "base64"));
    }
    return { file: fileName, ...info, ...meta };
  }

  close() {
    try {
      this.ws.close();
    } catch {
      // ignore
    }
  }
}

async function killTree(proc) {
  if (!proc?.pid || proc.exitCode !== null) return;
  if (process.platform === "win32") {
    await new Promise((resolve) => {
      const k = spawn("taskkill", ["/PID", String(proc.pid), "/T", "/F"], { stdio: "ignore" });
      k.once("exit", resolve);
      k.once("error", resolve);
    });
    return;
  }
  try {
    process.kill(-proc.pid, "SIGTERM");
  } catch {
    try { proc.kill("SIGTERM"); } catch {}
  }
  await sleep(300);
  if (proc.exitCode === null) {
    try {
      process.kill(-proc.pid, "SIGKILL");
    } catch {
      try { proc.kill("SIGKILL"); } catch {}
    }
  }
}

async function launchChrome(browserBin, profileDir, allowedOrigins) {
  const proc = spawn(
    browserBin,
    [
      "--headless=new",
      "--no-sandbox",
      "--disable-gpu",
      "--disable-dev-shm-usage",
      "--remote-debugging-port=0",
      `--user-data-dir=${profileDir}`,
      "about:blank"
    ],
    { stdio: ["ignore", "ignore", "pipe"], detached: process.platform !== "win32" }
  );
  let stderr = "";
  const wsUrl = await new Promise((resolve, reject) => {
    const t = setTimeout(() => reject(new Error("Chrome launch timeout")), 20_000);
    proc.stderr.on("data", (chunk) => {
      stderr += chunk.toString();
      const m = stderr.match(/DevTools listening on (ws:\/\/\S+)/);
      if (m) {
        clearTimeout(t);
        resolve(m[1]);
      }
    });
    proc.once("exit", (code) => {
      clearTimeout(t);
      reject(new Error(`Chrome exited ${code}: ${stderr}`));
    });
  });
  const base = wsUrl.replace(/^ws:/, "http:").split("/devtools/")[0];
  const targets = await (await fetch(`${base}/json/list`)).json();
  const page = targets.find((x) => x.type === "page") || targets[0];
  const cdp = new CdpClient(page.webSocketDebuggerUrl, allowedOrigins);
  await cdp.connect();
  await cdp.send("Page.enable");
  await cdp.send("Runtime.enable");
  await cdp.send("Network.enable");
  await cdp.send("Fetch.enable", { patterns: [{ urlPattern: "*" }] });
  const version = await cdp.send("Browser.getVersion");
  return { proc, cdp, version };
}

async function closeChrome(proc, cdp, profileDir, removeProfile = true) {
  if (cdp) {
    try {
      await cdp.send("Emulation.clearDeviceMetricsOverride");
    } catch {
      // ignore
    }
    cdp.close();
  }
  await killTree(proc);
  if (removeProfile && profileDir) {
    for (let i = 0; i < 5; i++) {
      try {
        fs.rmSync(profileDir, { recursive: true, force: true });
        if (!fs.existsSync(profileDir)) break;
      } catch {
        await sleep(200);
      }
    }
  }
}

async function auditIsolation(cdp, { allowLocalePref = false, expectedLocale = null }) {
  const snap = await cdp.eval(`(async () => {
    if (!window.indexedDB || typeof window.indexedDB.databases !== "function") {
      return { apiError: "indexedDB.databases unavailable — fail closed" };
    }
    if (!navigator.serviceWorker || typeof navigator.serviceWorker.getRegistrations !== "function") {
      return { apiError: "serviceWorker.getRegistrations unavailable — fail closed" };
    }
    const dbs = await window.indexedDB.databases();
    const regs = await navigator.serviceWorker.getRegistrations();
    const lsKeys = Object.keys(window.localStorage).sort();
    const lsMap = {};
    for (const k of lsKeys) lsMap[k] = window.localStorage.getItem(k);
    return {
      apiError: null,
      dbCount: dbs.length,
      swCount: regs.length,
      swControlled: Boolean(navigator.serviceWorker.controller),
      lsKeys,
      localeValue: lsMap["geobal.locale"] ?? null,
      ssCount: window.sessionStorage.length,
      hasCookies: document.cookie.length > 0,
      hasManifestLink: Boolean(document.querySelector('link[rel="manifest"]'))
    };
  })()`);

  if (snap.apiError) throw new Error(snap.apiError);
  const okStorage = !allowLocalePref
    ? snap.lsKeys.length === 0
    : snap.lsKeys.every((k) => k === "geobal.locale") && (expectedLocale === null || snap.localeValue === expectedLocale);
  const ok =
    snap.dbCount === 0 &&
    snap.swCount === 0 &&
    !snap.swControlled &&
    snap.ssCount === 0 &&
    !snap.hasCookies &&
    !snap.hasManifestLink &&
    okStorage;
  return { ok, ...snap };
}

async function proveDemoReadiness(cdp) {
  const res = await cdp.waitFor(
    `Boolean(document.querySelector("h1") && document.querySelector("[aria-label='Synthetic observation stage'] button") && document.querySelector("button[role='tab']"))`,
    12_000,
    100
  );
  if (!res.ok) return { ok: false, reason: "Missing hero/stage/tab controls" };
  // Prove React event handler active by clicking Review (with bounded retry for hydration) and returning to Field.
  const deadline = Date.now() + 10_000;
  let sawReview = false;
  let attempts = 0;
  while (Date.now() < deadline) {
    attempts++;
    await cdp.clickCenter(`[...document.querySelectorAll("[aria-label='Synthetic observation stage'] button")][1]`);
    const hit = await cdp.waitFor(
      `[...document.querySelectorAll("[aria-label='Synthetic observation stage'] button")][1]?.getAttribute("aria-pressed") === "true"`,
      600,
      80
    );
    if (hit.ok) {
      sawReview = true;
      break;
    }
    await sleep(150);
  }
  if (!sawReview) {
    return {
      ok: false,
      reason: `Review handler did not activate after ${attempts} attempts (errors=${JSON.stringify(cdp.consoleErrors)}, exceptions=${JSON.stringify(cdp.exceptions)})`
    };
  }
  await cdp.clickCenter(`[...document.querySelectorAll("[aria-label='Synthetic observation stage'] button")][0]`);
  const backField = await cdp.waitFor(
    `[...document.querySelectorAll("[aria-label='Synthetic observation stage'] button")][0]?.getAttribute("aria-pressed") === "true"`,
    5_000,
    80
  );
  return { ok: backField.ok, attempts, reason: backField.ok ? null : "Could not return to Field stage" };
}

async function generateContactSheet(browserBin, shotsDir, entries) {
  const tiles = entries
    .filter((e) => e.file !== "index-contact-sheet.png" && fs.existsSync(path.join(shotsDir, e.file)))
    .slice(0, 36);
  const htmlParts = tiles.map((e) => {
    const b64 = fs.readFileSync(path.join(shotsDir, e.file)).toString("base64");
    return `<figure style="margin:0;border:1px solid #214A40;background:#082420;padding:8px;border-radius:6px;">
      <img src="data:image/png;base64,${b64}" style="width:100%;height:170px;object-fit:cover;object-position:top;display:block;border-radius:4px;background:#051916;" />
      <figcaption style="margin-top:6px;font:11px/1.3 system-ui,sans-serif;color:#E8F7E9;word-break:break-word;">
        <strong>${e.file}</strong><br/><span style="color:#A5C4B6;">${e.viewport || ""} · ${e.locale || ""} · ${e.state || ""}</span>
      </figcaption>
    </figure>`;
  });
  const html = `<!doctype html><html><head><meta charset="utf-8"/></head><body style="margin:0;padding:20px;background:#051916;color:#F1F4EC;font-family:system-ui,sans-serif;">
    <h1 style="margin:0 0 6px;font-size:20px;font-weight:600;">GEOBAL INTELLIGENCE — Milestone B Local Visual Review Index</h1>
    <p style="margin:0 0 16px;font-size:12px;color:#A5C4B6;">Production static export (apps/public-demo/out) · Synthetic demo data only · CropVision NOT_TRAINED · Public exposure BLOCKED</p>
    <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:12px;">${htmlParts.join("")}</div>
  </body></html>`;
  const tmpHtml = path.join(os.tmpdir(), `geobal-b-sheet-${Date.now()}.html`);
  const profileDir = fs.mkdtempSync(path.join(os.tmpdir(), "geobal-b-sheet-"));
  fs.writeFileSync(tmpHtml, html, "utf8");
  let proc = null;
  let cdp = null;
  try {
    const fileOrigin = "file://";
    const launched = await launchChrome(browserBin, profileDir, [fileOrigin]);
    proc = launched.proc;
    cdp = launched.cdp;
    await cdp.setViewport(1600, 1200, false, 1);
    await cdp.send("Page.navigate", { url: `file:///${tmpHtml.replace(/\\/g, "/")}` });
    await sleep(400);
    await cdp.waitForImagesAndFonts();
    const h = await cdp.eval("document.documentElement.scrollHeight");
    const { data } = await cdp.send("Page.captureScreenshot", {
      format: "png",
      captureBeyondViewport: true,
      clip: { x: 0, y: 0, width: 1600, height: Math.min(h, 6000), scale: 1 }
    });
    fs.writeFileSync(path.join(shotsDir, "index-contact-sheet.png"), Buffer.from(data, "base64"));
    return { file: "index-contact-sheet.png", innerWidth: 1600, innerHeight: Math.min(h, 6000), tileCount: tiles.length, area: "INDEX", viewport: "1600px", locale: "multi", state: "Visual review index contact sheet" };
  } finally {
    await closeChrome(proc, cdp, profileDir, true);
    try { fs.rmSync(tmpHtml, { force: true }); } catch {}
  }
}

async function generateLocalSocialPreview(browserBin, outDir, shotsDir) {
  const indexHtml = fs.readFileSync(path.join(outDir, "index.html"), "utf8");
  const titleMatch = indexHtml.match(/<title>([^<]+)<\/title>/i);
  const ogTitle = indexHtml.match(/<meta[^>]+property="og:title"[^>]+content="([^"]+)"/i);
  const ogDesc = indexHtml.match(/<meta[^>]+property="og:description"[^>]+content="([^"]+)"/i);
  const bannerB64 = fs.readFileSync(path.join(outDir, "brand", "geobal-cover-banner.jpg")).toString("base64");
  const esc = (s) => String(s || "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const html = `<!doctype html><html><head><meta charset="utf-8"/></head><body style="margin:0;padding:32px;background:#0D1513;font-family:system-ui,sans-serif;color:#F1F4EC;">
    <p style="margin:0 0 16px;font-size:12px;letter-spacing:0.12em;text-transform:uppercase;color:#B4E9C4;">Local offline social sharing preview (no external validator, no live URL)</p>
    <article style="max-width:600px;overflow:hidden;border-radius:12px;border:1px solid #2A4F45;background:#082420;">
      <img src="data:image/jpeg;base64,${bannerB64}" style="width:100%;height:315px;object-fit:cover;display:block;" />
      <div style="padding:18px 20px;">
        <p style="margin:0 0 6px;font-size:11px;text-transform:uppercase;letter-spacing:0.1em;color:#A5C4B6;">(Origin deferred — pending owner approval)</p>
        <h2 style="margin:0 0 8px;font-size:20px;line-height:1.25;color:#F1F4EC;">${esc(ogTitle?.[1] || titleMatch?.[1])}</h2>
        <p style="margin:0;font-size:14px;line-height:1.45;color:#C8DED3;">${esc(ogDesc?.[1])}</p>
      </div>
    </article>
  </body></html>`;
  const tmpHtml = path.join(os.tmpdir(), `geobal-b3-social-${Date.now()}.html`);
  const profileDir = fs.mkdtempSync(path.join(os.tmpdir(), "geobal-b3-social-"));
  fs.writeFileSync(tmpHtml, html, "utf8");
  let proc = null;
  let cdp = null;
  try {
    const launched = await launchChrome(browserBin, profileDir, ["file://"]);
    proc = launched.proc;
    cdp = launched.cdp;
    await cdp.setViewport(720, 560, false, 1);
    await cdp.send("Page.navigate", { url: `file:///${tmpHtml.replace(/\\/g, "/")}` });
    await sleep(300);
    await cdp.waitForImagesAndFonts();
    const { data } = await cdp.send("Page.captureScreenshot", { format: "png" });
    fs.writeFileSync(path.join(shotsDir, "b3-local-social-preview.png"), Buffer.from(data, "base64"));
    return { file: "b3-local-social-preview.png", innerWidth: 720, innerHeight: 560, area: "SEO", viewport: "720x560", locale: "en", state: "Offline social sharing card preview" };
  } finally {
    await closeChrome(proc, cdp, profileDir, true);
    try { fs.rmSync(tmpHtml, { force: true }); } catch {}
  }
}

async function waitForHttp(url, timeoutMs = 25_000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const r = await fetch(url);
      if (r.status < 500) return;
    } catch {}
    await sleep(250);
  }
  throw new Error(`Timed out waiting for ${url}`);
}

async function main() {
  const args = parseArgs(process.argv);
  const checkedOutSha = getCheckedOutSha();
  const checkedOutTreeSha = getCheckedOutTreeSha();
  const browserBin = findBrowserExecutable();
  if (!browserBin) throw new Error("No Chrome/Edge binary found");
  const outDir = path.resolve(args.outDir);
  const shotsDir = args.ciMode ? null : args.shotsDir;
  if (shotsDir) fs.mkdirSync(path.resolve(shotsDir), { recursive: true });

  const { server, serverHits, cspHeader } = createStrictStaticServer(outDir);
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  const port = server.address().port;
  const origin = `http://127.0.0.1:${port}`;
  const baseUrl = `${origin}/`;

  const report = {
    verifiedAt: new Date().toISOString(),
    checkedOutSha,
    checkedOutTreeSha,
    ciMode: args.ciMode,
    buildMode: "PRODUCTION_STATIC_EXPORT_LOOPBACK",
    browserBinary: browserBin,
    browserVersion: null,
    origin,
    cspHeader,
    cspViolations: [],
    checks: {},
    deniedRouteProbes: [],
    transferSummary: {},
    localeViewportMatrix: [],
    reviewCardBoundsChecks: [],
    extraWidthChecks: [],
    mobileHeroComposition320: null,
    privacySectionCheck: null,
    footerNavCheck: null,
    keyboardChecks: {},
    reducedMotionCheck: null,
    securityUrlProbe: null,
    farmerPwaCrossOriginControl: null,
    captures: [],
    consoleErrors: [],
    consoleWarnings: [],
    exceptions: [],
    forbiddenEgress: []
  };

  let mainProfile = null;
  let mainProc = null;
  let mainCdp = null;

  try {
    // D01: Direct HTTP route denial probes (real HTTP 404, no SPA fallback, no redirect)
    const deniedPaths = [
      "/discover",
      "/scan",
      "/farms",
      "/advisor",
      "/more",
      "/surveillance",
      "/monitoring",
      "/reports",
      "/datasets",
      "/evaluation",
      "/login",
      "/api",
      "/api/v1/health",
      "/sw.js",
      "/manifest.json",
      "/unknown/deep/path"
    ];
    for (const p of deniedPaths) {
      const res = await fetch(`${origin}${p}`, { redirect: "manual" });
      const body = await res.text();
      const hasSecHeaders =
        res.headers.get("x-content-type-options") === "nosniff" &&
        res.headers.get("referrer-policy") === "no-referrer" &&
        Boolean(res.headers.get("content-security-policy"));
      const ok = res.status === 404 && hasSecHeaders && body.includes("404") && body.includes("noindex") && !body.includes("/farms") && !body.includes("/api/v1/");
      report.deniedRouteProbes.push({ path: p, status: res.status, hasSecHeaders, location: res.headers.get("location"), ok });
    }
    const rootRes = await fetch(baseUrl, { redirect: "manual" });
    report.checks.D01_direct_routes_and_404 = {
      rootStatus: rootRes.status,
      allDenied404: report.deniedRouteProbes.every((x) => x.ok),
      ok: rootRes.status === 200 && report.deniedRouteProbes.every((x) => x.ok)
    };

    // Main disposable profile — D01..D06 + visual captures
    mainProfile = fs.mkdtempSync(path.join(os.tmpdir(), "geobal-b-demo-main-"));
    const launched = await launchChrome(browserBin, mainProfile, [origin]);
    mainProc = launched.proc;
    mainCdp = launched.cdp;
    report.browserVersion = launched.version.product;

    // Cold visit + initial transfer measurement (using loadingFinished + serverHits bytes)
    await mainCdp.setViewport(1440, 900, false, 1);
    await mainCdp.send("Page.addScriptToEvaluateOnNewDocument", {
      source: `window.__geobalCspViolations = []; window.addEventListener("securitypolicyviolation", (e) => { window.__geobalCspViolations.push({ violatedDirective: e.violatedDirective, blockedURI: e.blockedURI }); });`
    });
    mainCdp.networkResponses = [];
    mainCdp.loadingFinishedBytes = 0;
    mainCdp.loadingFinishedCount = 0;
    const coldHitsStart = serverHits.length;
    await mainCdp.send("Page.navigate", { url: baseUrl });
    const ready = await proveDemoReadiness(mainCdp);
    if (!ready.ok) throw new Error(`Demo readiness failed: ${ready.reason}`);
    await mainCdp.eval("window.scrollTo(0, 0)");
    await sleep(120);
    await mainCdp.waitForImagesAndFonts();
    await sleep(300);

    const coldTotal = mainCdp.loadingFinishedBytes;
    const coldServerBytes = serverHits
      .slice(coldHitsStart)
      .filter((h) => h.status === 200)
      .reduce((acc, h) => acc + (h.bytes || 0), 0);
    const coldApiCalls = mainCdp.networkRequests.filter((r) => r.url.includes("/api/")).length;
    const initialIsolation = await auditIsolation(mainCdp, { allowLocalePref: false });

    // Capture full desktop & hero 1440
    report.captures.push(await mainCdp.shot(shotsDir, "b-demo-hero-1440x900-en.png", { meta: { area: "HERO", viewport: "1440x900", locale: "en", state: "Hero desktop" } }));
    report.captures.push(await mainCdp.shot(shotsDir, "b-demo-full-1440x900-en.png", { fullPage: true, meta: { area: "FULL", viewport: "1440x900", locale: "en", state: "Full page desktop" } }));

    // D02 + D04: Authentic keyboard story navigation (Tab, Shift+Tab, Enter, Space, ArrowRight, End, Reset)
    // Focus top skip link first so sequential Tab traversal starts cleanly at the document top (not after Field).
    await mainCdp.eval(`window.scrollTo(0, 0); document.querySelector("a[href='#discover-main']")?.focus();`);
    await sleep(80);
    let tabReachedStage = false;
    for (let i = 0; i < 20; i++) {
      await mainCdp.dispatchKey("Tab", "Tab", 9);
      const onField = await mainCdp.eval(`Boolean(document.activeElement?.matches("[aria-label='Synthetic observation stage'] button") && document.activeElement.textContent.trim() === "Field")`);
      if (onField) { tabReachedStage = true; break; }
    }
    await mainCdp.dispatchKey("ArrowRight", "ArrowRight", 39);
    const sawReviewKb = await mainCdp.waitFor(`document.body.innerText.includes("Awaiting expert review")`, 3_000);
    await mainCdp.eval(`document.querySelector("[data-review-card='true']")?.scrollIntoView({ block: "center" })`);
    await sleep(100);
    report.captures.push(await mainCdp.shot(shotsDir, "b-demo-stage-review-1440x900.png", { meta: { area: "STORY", viewport: "1440x900", locale: "en", state: "Story Review stage (wrapping card)" } }));
    await mainCdp.dispatchKey("End", "End", 35);
    const sawRegionKb = await mainCdp.waitFor(`document.body.innerText.includes("A pattern worth checking")`, 3_000);
    report.captures.push(await mainCdp.shot(shotsDir, "b-demo-stage-region-1440x900.png", { meta: { area: "STORY", viewport: "1440x900", locale: "en", state: "Story Region stage" } }));
    // Verify genuine Tab + Enter (\r) on Reset and Shift+Tab + Space (" ") on Next
    let tabToReset = false;
    for (let i = 0; i < 6; i++) {
      await mainCdp.dispatchKey("Tab", "Tab", 9);
      const onReset = await mainCdp.eval(`Boolean(document.activeElement?.tagName === "BUTTON" && document.activeElement.textContent.trim() === "Reset")`);
      if (onReset) { tabToReset = true; break; }
    }
    await mainCdp.dispatchKey("Enter", "Enter", 13, "\r");
    const sawReset = await mainCdp.waitFor(`document.body.innerText.includes("An offline field report")`, 3_000);
    let shiftTabToNext = false;
    for (let i = 0; i < 4; i++) {
      await mainCdp.dispatchKey("Tab", "Tab", 9, undefined, 8);
      const onNext = await mainCdp.eval(`Boolean(document.activeElement?.tagName === "BUTTON" && document.activeElement.textContent.trim() === "Next")`);
      if (onNext) { shiftTabToNext = true; break; }
    }
    await mainCdp.dispatchKey(" ", "Space", 32, " ");
    const sawSpaceNext = await mainCdp.waitFor(`document.body.innerText.includes("Awaiting expert review")`, 3_000);
    await mainCdp.clickCenter(`[...document.querySelectorAll("#story button")].find(b => b.textContent.trim() === "Reset")`);
    await mainCdp.waitFor(`document.body.innerText.includes("An offline field report")`, 3_000);
    report.captures.push(await mainCdp.shot(shotsDir, "b-demo-stage-field-1440x900.png", { meta: { area: "STORY", viewport: "1440x900", locale: "en", state: "Story Field stage" } }));

    // All 4 workspace previews (keyboard ArrowDown, centered so all 4 Command SVG cells are fully visible)
    await mainCdp.eval(`document.getElementById("ws-tab-farmer")?.scrollIntoView({ block: "center" }); document.getElementById("ws-tab-farmer")?.focus();`);
    await sleep(140);
    report.captures.push(await mainCdp.shot(shotsDir, "b-demo-ws-farmer-1440x900.png", { meta: { area: "WORKSPACE", viewport: "1440x900", locale: "en", state: "Farmer preview (focus)" } }));
    await mainCdp.dispatchKey("ArrowDown", "ArrowDown", 40);
    const wsOpsOk = await mainCdp.waitFor(`Boolean(document.querySelector("[data-workspace-preview='operations']"))`, 3_000);
    await mainCdp.eval(`document.getElementById("ws-panel-operations")?.scrollIntoView({ block: "center" })`);
    await sleep(120);
    report.captures.push(await mainCdp.shot(shotsDir, "b-demo-ws-operations-1440x900.png", { meta: { area: "WORKSPACE", viewport: "1440x900", locale: "en", state: "Operations preview" } }));
    await mainCdp.dispatchKey("ArrowDown", "ArrowDown", 40);
    const wsCmdOk = await mainCdp.waitFor(`Boolean(document.querySelector("[data-workspace-preview='command']"))`, 3_000);
    await mainCdp.eval(`document.getElementById("ws-panel-command")?.scrollIntoView({ block: "center" })`);
    await sleep(160);
    const cmdText = await mainCdp.eval(`document.getElementById("ws-panel-command")?.innerText || ""`);
    report.captures.push(await mainCdp.shot(shotsDir, "b-demo-ws-command-1440x900.png", { meta: { area: "WORKSPACE", viewport: "1440x900", locale: "en", state: "Command preview (k<10)" } }));
    await mainCdp.dispatchKey("ArrowDown", "ArrowDown", 40);
    const wsResOk = await mainCdp.waitFor(`Boolean(document.querySelector("[data-workspace-preview='research']"))`, 3_000);
    await mainCdp.eval(`document.getElementById("ws-panel-research")?.scrollIntoView({ block: "center" })`);
    await sleep(120);
    report.captures.push(await mainCdp.shot(shotsDir, "b-demo-ws-research-1440x900.png", { meta: { area: "WORKSPACE", viewport: "1440x900", locale: "en", state: "Research preview" } }));

    // Engines, Science, Privacy, Footer captures + privacy & footer navigation checks
    await mainCdp.eval(`document.getElementById("engines")?.scrollIntoView({ block: "start" })`);
    await sleep(140);
    report.captures.push(await mainCdp.shot(shotsDir, "b-demo-engines-1440x900.png", { meta: { area: "ENGINES", viewport: "1440x900", locale: "en", state: "8 intelligence engines" } }));
    await mainCdp.eval(`document.getElementById("science")?.scrollIntoView({ block: "start" })`);
    await sleep(140);
    report.captures.push(await mainCdp.shot(shotsDir, "b-demo-science-1440x900.png", { meta: { area: "SCIENCE", viewport: "1440x900", locale: "en", state: "Scientific limitations" } }));
    await mainCdp.eval(`document.getElementById("privacy")?.scrollIntoView({ block: "start" })`);
    await sleep(140);
    const privacyInfo = await mainCdp.eval(`(() => {
      const el = document.getElementById("privacy");
      return {
        exists: Boolean(el),
        hasLocaleKeyNote: Boolean(el?.innerText.includes("geobal.locale")),
        noRawPossibleSymptom: !document.body.innerText.includes("POSSIBLE_SYMPTOM")
      };
    })()`);
    report.privacySectionCheck = { ...privacyInfo, ok: privacyInfo.exists && privacyInfo.hasLocaleKeyNote && privacyInfo.noRawPossibleSymptom };
    report.captures.push(await mainCdp.shot(shotsDir, "b3-demo-privacy-1440x900.png", { meta: { area: "PRIVACY", viewport: "1440x900", locale: "en", state: "Draft privacy & demo disclosure" } }));
    await mainCdp.eval(`document.querySelector("footer")?.scrollIntoView({ block: "end" })`);
    await sleep(250);
    const footerInfo = await mainCdp.eval(`(() => {
      const links = [...document.querySelectorAll("footer nav a[href]")];
      return {
        hrefs: links.map(a => a.getAttribute("href")),
        allHash: links.every(a => (a.getAttribute("href") || "").startsWith("#")),
        minHeight: Math.min(...links.map(a => Math.round(a.getBoundingClientRect().height)))
      };
    })()`);
    report.captures.push(await mainCdp.shot(shotsDir, "b-demo-footer-1440x900.png", { meta: { area: "FOOTER", viewport: "1440x900", locale: "en", state: "Compact footer (6 same-page links)" } }));
    await mainCdp.eval(`document.querySelector("footer nav a[href='#top']")?.focus()`);
    const topFocused = await mainCdp.eval(`document.activeElement?.getAttribute("href") === "#top"`);
    await mainCdp.dispatchKey("Enter", "Enter", 13, "\r");
    await mainCdp.waitFor(`window.scrollY < 40`, 2_500, 60);
    const scrolledTop = await mainCdp.eval(`window.scrollY < 40`);
    report.footerNavCheck = {
      ...footerInfo,
      topFocused,
      scrolledTop,
      ok:
        JSON.stringify(footerInfo.hrefs) === JSON.stringify(["#story", "#workspaces", "#engines", "#science", "#privacy", "#top"]) &&
        footerInfo.allHash &&
        footerInfo.minHeight >= 44 &&
        topFocused &&
        scrolledTop
    };

    // Post-demo isolation (still ZERO localStorage!)
    const postDemoIsolation = await auditIsolation(mainCdp, { allowLocalePref: false });

    // Reduced motion check at 1440x900 scrolled
    await mainCdp.send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
    await mainCdp.eval("window.scrollTo(0, 320)");
    await sleep(180);
    const globeTransformReduced = await mainCdp.eval(`getComputedStyle(document.querySelector("img[src='/brand/field-globe-960.webp']")).transform`);
    report.reducedMotionCheck = {
      globeTransformReduced,
      ok: globeTransformReduced === "none"
    };
    report.captures.push(await mainCdp.shot(shotsDir, "b-demo-reduced-motion-1440x900.png", { meta: { area: "A11Y", viewport: "1440x900", locale: "en", state: "Reduced motion (scroll 320)" } }));
    await mainCdp.send("Emulation.setEmulatedMedia", { features: [] });
    await mainCdp.eval("window.scrollTo(0, 0)");

    // D05: Extra English hero widths (768x1024, 1024x640, 1920x1080)
    for (const [w, h, mob] of [[768, 1024, false], [1024, 640, false], [1920, 1080, false]]) {
      await mainCdp.setViewport(w, h, mob, 1);
      const metrics = await mainCdp.eval(`({
        innerWidth: window.innerWidth,
        overflowX: document.documentElement.scrollWidth > window.innerWidth + 1,
        h1Text: document.querySelector("h1")?.innerText.replace(/\\s+/g, " ").trim()
      })`);
      report.extraWidthChecks.push({ width: w, height: h, ...metrics });
      report.captures.push(await mainCdp.shot(shotsDir, `b-demo-hero-${w}x${h}-en.png`, { meta: { area: "HERO", viewport: `${w}x${h}`, locale: "en", state: "Hero responsive" } }));
    }

    // Mobile hero 390 + mobile 4 workspace previews + mobile menu open/close + Escape focus return
    await mainCdp.setViewport(390, 844, true, 1);
    report.captures.push(await mainCdp.shot(shotsDir, "b-demo-hero-390x844-en.png", { meta: { area: "HERO", viewport: "390x844", locale: "en", state: "Hero mobile (menu closed)" } }));
    report.captures.push(await mainCdp.shot(shotsDir, "b-demo-full-390x844-en.png", { fullPage: true, meta: { area: "FULL", viewport: "390x844", locale: "en", state: "Full page mobile" } }));
    for (const wsId of ["farmer", "operations", "command", "research"]) {
      await mainCdp.clickCenter(`document.getElementById("ws-tab-${wsId}")`);
      await mainCdp.waitFor(`Boolean(document.querySelector("[data-workspace-preview='${wsId}']"))`, 3_000);
      await mainCdp.eval(`document.getElementById("ws-panel-${wsId}")?.scrollIntoView({ block: "center" })`);
      await sleep(120);
      report.captures.push(await mainCdp.shot(shotsDir, `b-demo-ws-${wsId}-390x844.png`, { meta: { area: "WORKSPACE_MOBILE", viewport: "390x844", locale: "en", state: `${wsId} preview mobile` } }));
    }
    await mainCdp.eval("window.scrollTo(0, 0)");
    await sleep(100);
    await mainCdp.clickCenter(`document.querySelector("header button[aria-label='Menu']")`);
    await mainCdp.waitFor(`document.querySelector("header button[aria-label='Menu']")?.getAttribute("aria-expanded") === "true"`, 3_000);
    report.captures.push(await mainCdp.shot(shotsDir, "b-demo-mobile-menu-open-390x844.png", { meta: { area: "NAV", viewport: "390x844", locale: "en", state: "Mobile menu open" } }));
    await mainCdp.dispatchKey("Escape", "Escape", 27);
    const escReturned = await mainCdp.eval(`(() => {
      const b = document.querySelector("header button[aria-label='Menu']");
      return Boolean(b && b.getAttribute("aria-expanded") === "false" && document.activeElement === b);
    })()`);
    report.keyboardChecks = {
      tabReachedStage,
      storyArrowRight: sawReviewKb.ok,
      storyEnd: sawRegionKb.ok,
      tabToResetEnter: tabToReset && sawReset.ok,
      shiftTabToNextSpace: shiftTabToNext && sawSpaceNext.ok,
      wsOpsOk: wsOpsOk.ok,
      wsCmdOk: wsCmdOk.ok,
      wsResOk: wsResOk.ok,
      commandHasZeroCloudMissingSuppressed: /0 alerts/.test(cmdText) && /Cloud-excluded/.test(cmdText) && /No observation/.test(cmdText) && /k < 10/.test(cmdText),
      commandNoSuppressedLeak: !/n=9|0\.46/.test(cmdText),
      mobileEscapeFocusReturn: escReturned
    };

    // D05: 5 locales x 3 widths (320x660, 390x844, 1440x900)
    const setLocale = async (loc) => {
      await mainCdp.eval(`(() => {
        const sel = document.getElementById("discover-locale") || document.getElementById("discover-mobile-locale");
        if (!sel) throw new Error("No locale select");
        Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set.call(sel, ${JSON.stringify(loc)});
        sel.dispatchEvent(new Event("change", { bubbles: true }));
      })()`);
      await mainCdp.waitFor(`document.documentElement.lang === ${JSON.stringify(loc)}`, 3_000, 80);
      await sleep(120);
    };

    for (const [w, h, mob] of [[320, 660, true], [390, 844, true], [1440, 900, false]]) {
      await mainCdp.setViewport(w, h, mob, 1);
      for (const loc of ["en", "fr", "ha", "ig", "yo"]) {
        await setLocale(loc);
        if (w === 320 && loc === "en") {
          await mainCdp.eval("window.scrollTo(0, 0)");
          await sleep(100);
          const comp = await mainCdp.eval(`(() => {
            const h1 = document.querySelector("h1")?.getBoundingClientRect();
            const cta = document.querySelector("#top a[href='#story']:not(header a)")?.getBoundingClientRect();
            const globe = document.querySelector("img[src='/brand/field-globe-960.webp']")?.getBoundingClientRect();
            return {
              h1Bottom: h1 ? Math.round(h1.bottom) : null,
              ctaBottom: cta ? Math.round(cta.bottom) : null,
              globeTop: globe ? Math.round(globe.top) : null,
              globeBottom: globe ? Math.round(globe.bottom) : null,
              globeWidth: globe ? Math.round(globe.width) : null,
              globeHeight: globe ? Math.round(globe.height) : null
            };
          })()`);
          report.mobileHeroComposition320 = {
            ...comp,
            ok:
              comp.h1Bottom !== null && comp.h1Bottom <= 660 &&
              comp.ctaBottom !== null && comp.ctaBottom <= 660 &&
              comp.globeTop !== null && comp.globeTop < 660 &&
              comp.globeBottom !== null && comp.globeBottom <= 660 &&
              comp.globeWidth >= 140 && comp.globeHeight >= 140
          };
        }
        const st = await mainCdp.eval(`({
          lang: document.documentElement.lang,
          overflowX: document.documentElement.scrollWidth > window.innerWidth + 1,
          h1: document.querySelector("h1")?.innerText.replace(/\\s+/g, " ").trim()
        })`);
        report.localeViewportMatrix.push({ width: w, height: h, locale: loc, ...st });
        if ((w === 1440 && ["fr", "ha", "ig", "yo"].includes(loc)) || (w === 390 && ["fr", "ha", "ig", "yo"].includes(loc)) || (w === 320 && loc === "en")) {
          report.captures.push(await mainCdp.shot(shotsDir, `b-demo-hero-${w}x${h}-${loc}.png`, { meta: { area: "LOCALE", viewport: `${w}x${h}`, locale: loc, state: "Localized hero" } }));
        }
      }
    }

    // B.3A: Review card bounding-box & wrapping check across 5 locales x 4 widths + EN 1024x640, 1920x1080
    await mainCdp.clickCenter(`[...document.querySelectorAll("#story [role='group'] button")][1]`);
    await mainCdp.waitFor(`Boolean(document.querySelector("[data-review-card='true']"))`, 3_000);
    await mainCdp.clickCenter(`document.getElementById("ws-tab-operations")`);
    await mainCdp.waitFor(`Boolean(document.querySelector("[data-workspace-preview='operations']"))`, 3_000);

    for (const [w, h, mob, locs] of [
      [320, 660, true, ["en", "fr", "ha", "ig", "yo"]],
      [390, 844, true, ["en", "fr", "ha", "ig", "yo"]],
      [768, 1024, false, ["en", "fr", "ha", "ig", "yo"]],
      [1440, 900, false, ["en", "fr", "ha", "ig", "yo"]],
      [1024, 640, false, ["en"]],
      [1920, 1080, false, ["en"]]
    ]) {
      await mainCdp.setViewport(w, h, mob, 1);
      for (const loc of locs) {
        await setLocale(loc);
        await mainCdp.eval(`document.querySelector("[data-review-card='true']")?.scrollIntoView({ block: "center" })`);
        await sleep(60);
        const bc = await mainCdp.eval(`(() => {
          const card = document.querySelector("[data-review-card='true']");
          const cause = document.querySelector("[data-review-cause='true']");
          const ops = document.querySelector("[data-workspace-preview='operations']");
          if (!card || !cause) return { ok: false, reason: "missing_review_card" };
          const cr = card.getBoundingClientRect();
          const tr = cause.getBoundingClientRect();
          const rightPad = Math.round(cr.right - tr.right);
          const bottomPad = Math.round(cr.bottom - tr.bottom);
          const cardOverflow = card.scrollWidth > card.clientWidth + 1;
          const hasRawToken = document.body.innerText.includes("POSSIBLE_SYMPTOM") || Boolean(ops?.innerText.includes("POSSIBLE_SYMPTOM"));
          return {
            rightPad,
            bottomPad,
            cardOverflow,
            hasRawToken,
            ok: rightPad >= 8 && bottomPad >= 8 && !cardOverflow && !hasRawToken
          };
        })()`);
        report.reviewCardBoundsChecks.push({ width: w, height: h, locale: loc, ...bc });
        if ((w === 320 && loc === "en") || (w === 390 && loc === "fr") || (w === 1440 && loc === "ha")) {
          report.captures.push(await mainCdp.shot(shotsDir, `b3-review-card-${w}x${h}-${loc}.png`, { meta: { area: "REVIEW_BOUNDS", viewport: `${w}x${h}`, locale: loc, state: "Review card bounds check" } }));
        }
      }
    }
    await setLocale("en");
    await mainCdp.setViewport(1440, 900, false, 1);

    // Post-locale isolation: ONLY geobal.locale allowed
    await setLocale("yo");
    const postLocaleIsolation = await auditIsolation(mainCdp, { allowLocalePref: true, expectedLocale: "yo" });

    // Cached reload check (same returning profile, keeps geobal.locale)
    mainCdp.networkResponses = [];
    mainCdp.loadingFinishedBytes = 0;
    mainCdp.loadingFinishedCount = 0;
    const warmHitsStart = serverHits.length;
    await mainCdp.send("Page.reload", { ignoreCache: false });
    await proveDemoReadiness(mainCdp);
    await mainCdp.waitForImagesAndFonts();
    await sleep(200);
    const warmTotal = mainCdp.loadingFinishedBytes;
    const warmServerBytes = serverHits
      .slice(warmHitsStart)
      .filter((h) => h.status === 200)
      .reduce((acc, h) => acc + (h.bytes || 0), 0);
    const warmFromCache = mainCdp.networkResponses.filter((r) => r.fromDiskCache).length;
    const postReloadIsolation = await auditIsolation(mainCdp, { allowLocalePref: true, expectedLocale: "yo" });

    // Viewport-emulated 200% zoom check (720x450 CSS viewport at DPR 2 simulating 1440px @ 200% zoom)
    await mainCdp.setViewport(720, 450, false, 2);
    const zoomCheck = await mainCdp.eval(`({
      mode: "EMULATED_VIEWPORT_SCALE_720x450_DPR2",
      innerWidth: window.innerWidth,
      dpr: window.devicePixelRatio,
      overflowX: document.documentElement.scrollWidth > window.innerWidth + 1
    })`);
    report.zoomEmulationCheck = zoomCheck;

    // Reset locale to en for 404 screenshot & probe security-sensitive URL params
    await mainCdp.setViewport(1440, 900, false, 1);
    await setLocale("en");
    const securityUrl = `${origin}/?apiBase=http://127.0.0.1:9999&token=fake-test-token`;
    await mainCdp.send("Page.navigate", { url: securityUrl });
    await proveDemoReadiness(mainCdp);
    const secIsolation = await auditIsolation(mainCdp, { allowLocalePref: true, expectedLocale: "en" });
    report.securityUrlProbe = {
      url: securityUrl,
      ok: secIsolation.ok && mainCdp.forbiddenEgress.length === 0,
      isolation: secIsolation
    };

    // 404 screenshot
    await mainCdp.send("Page.navigate", { url: `${origin}/farms` });
    await mainCdp.waitFor(`document.body.innerText.includes("404")`, 4_000);
    report.captures.push(await mainCdp.shot(shotsDir, "b-demo-404-1440x900.png", { meta: { area: "404", viewport: "1440x900", locale: "en", state: "Deny-by-default static 404" } }));

    report.transferSummary = {
      coldLoadingFinishedEncodedBytes: coldTotal,
      coldServerBytes,
      warmLoadingFinishedEncodedBytes: warmTotal,
      warmServerBytes,
      warmFromDiskCacheCount: warmFromCache,
      coldApiCalls
    };
    report.checks.D02_isolation_and_zero_backend = {
      initialIsolation,
      postDemoIsolation,
      postLocaleIsolation,
      postReloadIsolation,
      ok: initialIsolation.ok && postDemoIsolation.ok && postLocaleIsolation.ok && postReloadIsolation.ok && coldApiCalls === 0
    };
    const cspViols = await mainCdp.eval(`window.__geobalCspViolations || []`);
    report.cspViolations = cspViols;
    report.consoleErrors = mainCdp.consoleErrors;
    report.consoleWarnings = mainCdp.consoleWarnings;
    report.exceptions = mainCdp.exceptions;
    report.forbiddenEgress = mainCdp.forbiddenEgress;
  } finally {
    await closeChrome(mainProc, mainCdp, mainProfile, true);
  }

  // D03: Cross-origin Farmer PWA isolation control (separate disposable profile)
  if (!args.skipFarmerCompat) {
    const farmerNextBin = path.join(REPO_ROOT, "node_modules", "next", "dist", "bin", "next");
    const farmerPort = 3241;
    const farmerOrigin = `http://127.0.0.1:${farmerPort}`;
    const farmerProc = spawn(process.execPath, [farmerNextBin, "start", "-H", "127.0.0.1", "-p", String(farmerPort)], {
      cwd: path.join(REPO_ROOT, "apps", "farmer-web"),
      stdio: "ignore",
      detached: process.platform !== "win32",
      env: { ...process.env, NODE_ENV: "production" }
    });
    const xProfile = fs.mkdtempSync(path.join(os.tmpdir(), "geobal-b-demo-xorigin-"));
    let xProc = null;
    let xCdp = null;
    try {
      await waitForHttp(`${farmerOrigin}/discover`);
      const launched = await launchChrome(browserBin, xProfile, [farmerOrigin, origin]);
      xProc = launched.proc;
      xCdp = launched.cdp;
      await xCdp.setViewport(1440, 900, false, 1);

      // First visit operational Farmer / (registers SW / IDB / cache on farmerOrigin)
      await xCdp.send("Page.navigate", { url: `${farmerOrigin}/` });
      await xCdp.waitFor(`document.body.innerText.includes("GEOBAL FARMER")`, 10_000);
      await sleep(800);
      const farmerState = await xCdp.eval(`(async () => {
        const dbs = await window.indexedDB.databases();
        const regs = await navigator.serviceWorker.getRegistrations();
        return { dbCount: dbs.length, swCount: regs.length };
      })()`);

      // Capture operational Farmer /discover compatibility screenshot
      await xCdp.send("Page.navigate", { url: `${farmerOrigin}/discover` });
      await xCdp.waitFor(`document.querySelector("h1")?.innerText.includes("From a leaf")`, 10_000);
      await sleep(300);
      report.captures.push(await xCdp.shot(shotsDir, "b-compat-farmer-discover-1440x900.png", { meta: { area: "COMPAT", viewport: "1440x900", locale: "en", state: "Operational Farmer /discover compatibility" } }));

      // Now visit isolated static public demo origin in the SAME browser profile
      await xCdp.send("Page.navigate", { url: baseUrl });
      const demoReady = await proveDemoReadiness(xCdp);
      const demoIso = await auditIsolation(xCdp, { allowLocalePref: false });
      report.farmerPwaCrossOriginControl = {
        farmerOriginDbCount: farmerState.dbCount,
        farmerOriginSwCount: farmerState.swCount,
        demoReady: demoReady.ok,
        demoIsolation: demoIso,
        ok: demoReady.ok && demoIso.ok
      };
    } finally {
      await closeChrome(xProc, xCdp, xProfile, true);
      await killTree(farmerProc);
    }
  }

  server.close();

  // Generate index contact sheet & offline local social sharing preview
  if (shotsDir && report.captures.length > 0) {
    const social = await generateLocalSocialPreview(browserBin, outDir, path.resolve(shotsDir));
    report.captures.push(social);
    const sheet = await generateContactSheet(browserBin, path.resolve(shotsDir), report.captures);
    report.captures.unshift(sheet);
  }

  const allLocalesClean = report.localeViewportMatrix.every((x) => !x.overflowX);
  const allExtrasClean = report.extraWidthChecks.every((x) => !x.overflowX);
  const allReviewBoundsClean = report.reviewCardBoundsChecks.length === 22 && report.reviewCardBoundsChecks.every((x) => x.ok);
  const allKbClean = Object.values(report.keyboardChecks).every(Boolean);
  const allZeroBrokenImages = report.captures.every((c) => !c.brokenImages || c.brokenImages.length === 0);
  const ok =
    report.checks.D01_direct_routes_and_404.ok &&
    report.checks.D02_isolation_and_zero_backend.ok &&
    (args.skipFarmerCompat || Boolean(report.farmerPwaCrossOriginControl?.ok)) &&
    allKbClean &&
    Boolean(report.privacySectionCheck?.ok) &&
    Boolean(report.footerNavCheck?.ok) &&
    Boolean(report.mobileHeroComposition320?.ok) &&
    allReviewBoundsClean &&
    Boolean(report.reducedMotionCheck?.ok) &&
    Boolean(report.securityUrlProbe?.ok) &&
    allLocalesClean &&
    allExtrasClean &&
    allZeroBrokenImages &&
    report.cspViolations.length === 0 &&
    report.forbiddenEgress.length === 0 &&
    report.exceptions.length === 0;

  report.ok = ok;
  report.serverHitsCount = serverHits.length;

  if (args.reportOut) {
    fs.mkdirSync(path.dirname(path.resolve(args.reportOut)), { recursive: true });
    fs.writeFileSync(path.resolve(args.reportOut), JSON.stringify(report, null, 2), "utf8");
  }

  console.log(
    JSON.stringify(
      {
        ok,
        checkedOutSha,
        checkedOutTreeSha,
        ciMode: args.ciMode,
        browserVersion: report.browserVersion,
        D01_ok: report.checks.D01_direct_routes_and_404.ok,
        D02_ok: report.checks.D02_isolation_and_zero_backend.ok,
        D03_ok: report.farmerPwaCrossOriginControl?.ok ?? null,
        D04_keyboard_ok: allKbClean,
        reviewBoundsPassed: report.reviewCardBoundsChecks.filter((x) => x.ok).length,
        reviewBoundsTotal: report.reviewCardBoundsChecks.length,
        privacySection_ok: report.privacySectionCheck?.ok ?? false,
        footerNav_ok: report.footerNavCheck?.ok ?? false,
        mobileHero320_ok: report.mobileHeroComposition320?.ok ?? false,
        mobileHero320: report.mobileHeroComposition320,
        reducedMotion_ok: report.reducedMotionCheck?.ok,
        securityUrl_ok: report.securityUrlProbe?.ok,
        cspViolationsCount: report.cspViolations.length,
        localeMatrixCount: report.localeViewportMatrix.length,
        localeOverflowAny: !allLocalesClean,
        extraWidthOverflowAny: !allExtrasClean,
        capturesCount: shotsDir ? report.captures.length : 0,
        brokenImagesAny: !allZeroBrokenImages,
        forbiddenEgressCount: report.forbiddenEgress.length,
        consoleErrorsCount: report.consoleErrors.length,
        exceptionsCount: report.exceptions.length,
        transferSummary: report.transferSummary
      },
      null,
      2
    )
  );
  console.log(`CHECKED_OUT_SHA=${checkedOutSha}`);
  console.log(`CHECKED_OUT_TREE_SHA=${checkedOutTreeSha}`);
  console.log(`REVIEW_CARD_BOUNDS=${report.reviewCardBoundsChecks.filter((x) => x.ok).length}/${report.reviewCardBoundsChecks.length}`);
  console.log(`CSP_VIOLATIONS=${report.cspViolations.length}`);
  console.log(`PUBLIC_DEMO_BROWSER_VERIFIED=${ok}`);
  if (!ok) process.exit(1);
}

main().catch((err) => {
  console.error("PUBLIC_DEMO_BROWSER_FAILED:", err);
  console.log("PUBLIC_DEMO_BROWSER_VERIFIED=false");
  process.exit(1);
});
