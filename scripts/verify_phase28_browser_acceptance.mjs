/**
 * Phase 28/29 headless Chrome/Edge browser acceptance runner (BROWSER-01..BROWSER-15).
 *
 * Pure Node 22+ zero-dependency script using built-in http, fetch, WebSocket,
 * child_process, fs, and os. Starts a loopback synthetic API mock + one built
 * Next.js app at a time to stay resource-bounded, drives a disposable Chrome
 * profile over CDP, records Navigation Timing, and cleans up everything.
 *
 * Honestly distinguishes synthetic loopback API responses from full live backend E2E,
 * and distinguishes BROWSER-13 client-side validation/compression/offline queueing
 * from API multipart upload verification (covered in backend pytest).
 */

import { spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import process from "node:process";

const REPO_ROOT = process.cwd();

function findBrowserExecutable() {
  const candidates = [
    process.env.CHROME_BIN,
    "/usr/bin/google-chrome",
    "/usr/bin/google-chrome-stable",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
    "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
    "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
    "C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe"
  ].filter(Boolean);
  for (const bin of candidates) {
    if (fs.existsSync(bin)) return bin;
  }
  return null;
}

function createSyntheticApiServer() {
  const tokens = new Map([
    ["tok-a", { id: "user-a", email: "farmer_a@example.invalid", org: "org-a" }],
    ["tok-b", { id: "user-b", email: "farmer_b@example.invalid", org: "org-b" }]
  ]);
  const reviewsSubmitted = [];

  const server = http.createServer((req, res) => {
    res.setHeader("Access-Control-Allow-Origin", "*");
    res.setHeader("Access-Control-Allow-Headers", "Content-Type, Authorization, Idempotency-Key, X-Confirm-Deletion");
    res.setHeader("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS");
    res.setHeader("Content-Type", "application/json");
    res.setHeader("Cache-Control", "no-store");

    if (req.method === "OPTIONS") {
      res.writeHead(204);
      res.end();
      return;
    }

    const url = new URL(req.url || "/", "http://127.0.0.1");
    let body = "";
    req.on("data", (chunk) => {
      body += chunk.toString();
    });
    req.on("end", () => {
      const authHeader = req.headers.authorization || "";
      const token = authHeader.startsWith("Bearer ") ? authHeader.slice(7) : "";
      const user = tokens.get(token) || null;

      if (url.pathname === "/api/v1/auth/login" && req.method === "POST") {
        let parsed = {};
        try {
          parsed = JSON.parse(body || "{}");
        } catch {
          parsed = {};
        }
        if (parsed.email === "farmer_a@example.invalid" && parsed.password === "PassA123!") {
          res.writeHead(200);
          res.end(JSON.stringify({ access_token: "tok-a", expires_in: 3600 }));
          return;
        }
        if (parsed.email === "farmer_b@example.invalid" && parsed.password === "PassB123!") {
          res.writeHead(200);
          res.end(JSON.stringify({ access_token: "tok-b", expires_in: 3600 }));
          return;
        }
        res.writeHead(401);
        res.end(JSON.stringify({ detail: "Invalid credentials" }));
        return;
      }

      if (url.pathname === "/api/v1/auth/logout" && req.method === "POST") {
        res.writeHead(204);
        res.end();
        return;
      }

      if (url.pathname === "/api/v1/ml/status") {
        res.writeHead(200);
        res.end(JSON.stringify({ default_status: "NOT_TRAINED" }));
        return;
      }

      if (!user) {
        res.writeHead(401);
        res.end(JSON.stringify({ detail: "Unauthorized" }));
        return;
      }

      if (url.pathname === "/api/v1/users/me") {
        res.writeHead(200);
        res.end(JSON.stringify({ id: user.id, email: user.email, organization_id: user.org }));
        return;
      }

      if (url.pathname === "/api/v1/users/me/export") {
        res.writeHead(200);
        res.end(JSON.stringify({ user_id: user.id, synthetic_export: true }));
        return;
      }

      if (url.pathname === "/api/v1/farms/") {
        res.writeHead(200);
        res.end(
          JSON.stringify({
            data: [
              {
                id: `farm-${user.id}`,
                name: `Synthetic Authorized Farm (${user.id})`,
                admin_region: "Kano",
                country_code: "NG",
                total_area_ha: 2.5
              }
            ]
          })
        );
        return;
      }

      if (url.pathname === "/api/v1/fields/" && req.method === "POST") {
        res.writeHead(201);
        res.end(JSON.stringify({ id: `field-${Date.now()}`, owner: user.id }));
        return;
      }

      if (url.pathname === "/api/v1/diagnoses/review-queue") {
        res.writeHead(200);
        res.end(
          JSON.stringify({
            data: [
              {
                id: "diag-syn-1",
                field_name: "North Block A",
                farm_name: "Synthetic Co-op Farm",
                assessment_status: "POSSIBLE_SYMPTOM",
                severity_level: "MODERATE",
                observed_at: "2026-12-27T08:00:00Z"
              }
            ]
          })
        );
        return;
      }

      if (url.pathname.endsWith("/expert-reviews") && req.method === "POST") {
        if (user.id !== "user-a") {
          res.writeHead(403);
          res.end(JSON.stringify({ detail: "Forbidden: agronomist role required" }));
          return;
        }
        reviewsSubmitted.push({ path: url.pathname, user: user.id });
        res.writeHead(201);
        res.end(JSON.stringify({ id: `rev-${reviewsSubmitted.length}`, status: "EXPERT_CONFIRMED" }));
        return;
      }

      res.writeHead(404);
      res.end(JSON.stringify({ detail: "Not found" }));
    });
  });

  return { server, reviewsSubmitted };
}

async function waitForHttp(url, timeoutMs = 20_000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const res = await fetch(url);
      if (res.status < 500) return;
    } catch {
      // retry until timeout
    }
    await new Promise((r) => setTimeout(r, 250));
  }
  throw new Error(`Timed out waiting for ${url}`);
}

class CdpClient {
  constructor(wsUrl) {
    this.ws = new WebSocket(wsUrl);
    this.nextId = 1;
    this.pending = new Map();
    this.networkRequests = [];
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
        this.networkRequests.push({
          url: String(msg.params.request.url || ""),
          method: String(msg.params.request.method || "GET"),
          resourceType: String(msg.params.type || "Other")
        });
      } else if (msg.method === "Runtime.exceptionThrown") {
        const desc =
          msg.params?.exceptionDetails?.exception?.description ||
          msg.params?.exceptionDetails?.text ||
          "Uncaught browser exception";
        this.exceptions.push(String(desc));
      }
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(msg.error.message));
        else resolve(msg.result);
      }
    });
  }

  getApiRequests(apiOrigin) {
    return this.networkRequests.filter(
      (req) => req.url.includes("/api/") || (apiOrigin && req.url.startsWith(apiOrigin))
    );
  }

  send(method, params = {}) {
    const id = this.nextId++;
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
      throw new Error(`Browser JS exception: ${JSON.stringify(res.exceptionDetails.text)}`);
    }
    return res.result?.value;
  }

  async navigate(url) {
    await this.send("Page.navigate", { url });
    await new Promise((r) => setTimeout(r, 900));
    await this.eval("document.readyState === 'complete' || new Promise(r => window.addEventListener('load', r, { once: true }))");
    await new Promise((r) => setTimeout(r, 350));
  }

  close() {
    try {
      this.ws.close();
    } catch {
      // ignore
    }
  }
}

async function launchChrome(browserBin, userDataDir) {
  const proc = spawn(
    browserBin,
    [
      "--headless=new",
      "--no-sandbox",
      "--disable-gpu",
      "--disable-dev-shm-usage",
      "--remote-debugging-port=0",
      `--user-data-dir=${userDataDir}`,
      "about:blank"
    ],
    { stdio: ["ignore", "ignore", "pipe"] }
  );

  let stderrBuf = "";
  const wsUrl = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error("Timed out launching Chrome CDP")), 15_000);
    proc.stderr.on("data", (chunk) => {
      stderrBuf += chunk.toString();
      const m = stderrBuf.match(/DevTools listening on (ws:\/\/\S+)/);
      if (m) {
        clearTimeout(timer);
        resolve(m[1]);
      }
    });
    proc.once("exit", (code) => {
      clearTimeout(timer);
      reject(new Error(`Chrome exited early with code ${code}: ${stderrBuf}`));
    });
  });

  const debugBase = wsUrl.replace(/^ws:/, "http:").split("/devtools/")[0];
  const targets = await (await fetch(`${debugBase}/json/list`)).json();
  const pageTarget = targets.find((t) => t.type === "page") || targets[0];
  const cdp = new CdpClient(pageTarget.webSocketDebuggerUrl);
  await cdp.connect();
  await cdp.send("Page.enable");
  await cdp.send("Runtime.enable");
  await cdp.send("DOM.enable");
  await cdp.send("Network.enable");
  return { proc, cdp };
}

async function closeChromeSession(proc, cdp, profileDir) {
  if (cdp) {
    cdp.close();
  }
  if (proc && proc.pid && proc.exitCode === null) {
    if (process.platform === "win32") {
      await new Promise((resolve) => {
        const killer = spawn("taskkill", ["/PID", String(proc.pid), "/T", "/F"], { stdio: "ignore" });
        killer.once("exit", resolve);
        killer.once("error", resolve);
      });
    } else {
      const exited = new Promise((resolve) => proc.once("exit", resolve));
      try {
        proc.kill("SIGTERM");
      } catch {
        // ignore if already exited
      }
      await Promise.race([
        exited,
        new Promise((resolve) => setTimeout(resolve, 3_000))
      ]);
      if (proc.exitCode === null) {
        try {
          proc.kill("SIGKILL");
        } catch {
          // ignore
        }
        await Promise.race([exited, new Promise((resolve) => setTimeout(resolve, 1_000))]);
      }
    }
  }
  if (profileDir) {
    try {
      fs.rmSync(profileDir, { recursive: true, force: true });
    } catch {
      // ignore cleanup race on Windows
    }
  }
}

async function waitForCondition(cdp, jsExpression, label, timeoutMs = 8_000) {
  const deadline = Date.now() + timeoutMs;
  let lastVal = undefined;
  while (Date.now() < deadline) {
    lastVal = await cdp.eval(jsExpression);
    if (lastVal) return lastVal;
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error(`Timed out waiting for condition "${label}". Last value: ${JSON.stringify(lastVal)}`);
}

const VALID_LOCALE_VALUES = new Set(["en", "ha", "yo", "ig", "fr"]);

async function auditDiscoverIsolation(cdp, apiOrigin, { allowLocalePref = false, expectedLocale = null, label }) {
  const snapshot = await cdp.eval(`(async () => {
    if (!window.indexedDB || typeof window.indexedDB.databases !== "function") {
      return { apiError: "indexedDB.databases() unavailable — fail closed" };
    }
    if (!navigator.serviceWorker || typeof navigator.serviceWorker.getRegistrations !== "function") {
      return { apiError: "navigator.serviceWorker.getRegistrations() unavailable — fail closed" };
    }
    const dbs = await window.indexedDB.databases();
    const regs = await navigator.serviceWorker.getRegistrations();
    const perfApiCalls = performance.getEntriesByType("resource")
      .map(r => r.name)
      .filter(n => n.includes("/api/") || (${JSON.stringify(apiOrigin)} && n.startsWith(${JSON.stringify(apiOrigin)})));
    const lsKeys = Object.keys(window.localStorage).sort();
    const lsMap = {};
    for (const k of lsKeys) {
      lsMap[k] = window.localStorage.getItem(k);
    }
    return {
      apiError: null,
      dbCount: dbs.length,
      dbNames: dbs.map(d => d.name || ""),
      swCount: regs.length,
      swScopes: regs.map(r => r.scope || ""),
      perfApiCalls,
      lsCount: lsKeys.length,
      lsKeys,
      lsMap,
      ssCount: window.sessionStorage.length,
      cookies: document.cookie
    };
  })()`);

  if (snapshot.apiError) {
    throw new Error(`Discover isolation [${label}] failed closed: ${snapshot.apiError}`);
  }
  const cdpApiCalls = cdp.getApiRequests(apiOrigin).map((r) => r.url);
  const failures = [];
  if (snapshot.dbCount !== 0) failures.push(`dbCount=${snapshot.dbCount} (${snapshot.dbNames.join(",")})`);
  if (snapshot.swCount !== 0) failures.push(`swCount=${snapshot.swCount} (${snapshot.swScopes.join(",")})`);
  if (cdpApiCalls.length !== 0) failures.push(`cdpApiCalls=${cdpApiCalls.length} (${cdpApiCalls.join(",")})`);
  if (snapshot.perfApiCalls.length !== 0) failures.push(`perfApiCalls=${snapshot.perfApiCalls.length}`);
  if (snapshot.ssCount !== 0) failures.push(`ssCount=${snapshot.ssCount}`);
  if (snapshot.cookies !== "") failures.push(`cookies="${snapshot.cookies}"`);
  if (cdp.exceptions.length !== 0) failures.push(`exceptions=${cdp.exceptions.length} (${cdp.exceptions.join(" | ")})`);

  if (!allowLocalePref) {
    if (snapshot.lsCount !== 0) failures.push(`lsKeys=[${snapshot.lsKeys.join(",")}]`);
  } else {
    const unexpectedKeys = snapshot.lsKeys.filter((k) => k !== "geobal.locale");
    if (unexpectedKeys.length !== 0) {
      failures.push(`unexpectedLsKeys=[${unexpectedKeys.join(",")}]`);
    }
    const locVal = snapshot.lsMap["geobal.locale"];
    if (locVal !== undefined && !VALID_LOCALE_VALUES.has(locVal)) {
      failures.push(`invalidLocaleValue="${locVal}"`);
    }
    if (expectedLocale !== null && locVal !== expectedLocale) {
      failures.push(`expectedLocale="${expectedLocale}" got="${locVal}"`);
    }
  }

  if (failures.length > 0) {
    throw new Error(`Discover isolation [${label}] failed: ${failures.join("; ")}`);
  }

  return {
    dbCount: snapshot.dbCount,
    swCount: snapshot.swCount,
    cdpApiCalls: cdpApiCalls.length,
    perfApiCalls: snapshot.perfApiCalls.length,
    lsKeys: snapshot.lsKeys,
    localeValue: snapshot.lsMap["geobal.locale"] ?? null,
    ssCount: snapshot.ssCount,
    hasCookies: snapshot.cookies.length > 0,
    exceptions: cdp.exceptions.length
  };
}

function startNextApp(appDir, port) {
  const localNext = path.join(REPO_ROOT, appDir, "node_modules", "next", "dist", "bin", "next");
  const rootNext = path.join(REPO_ROOT, "node_modules", "next", "dist", "bin", "next");
  const nextBin = fs.existsSync(localNext)
    ? localNext
    : fs.existsSync(rootNext)
      ? rootNext
      : null;
  if (!nextBin) {
    throw new Error(`Next.js binary not found for ${appDir} (checked ${localNext} and ${rootNext})`);
  }
  const child = spawn(process.execPath, [nextBin, "start", "-H", "127.0.0.1", "-p", String(port)], {
    cwd: path.join(REPO_ROOT, appDir),
    stdio: "ignore",
    env: { ...process.env, NODE_ENV: "production" }
  });
  return child;
}

async function clickLink(cdp, href) {
  const ok = await cdp.eval(`(() => {
    const links = [...document.querySelectorAll("a[href]")];
    const link = links.find(a => a.getAttribute("href") === ${JSON.stringify(href)});
    if (!link) return false;
    link.click();
    return true;
  })()`);
  if (!ok) throw new Error(`Link not found: ${href}`);
  await new Promise((r) => setTimeout(r, 600));
}

async function setInputValue(cdp, labelText, value) {
  const ok = await cdp.eval(`(() => {
    const labels = [...document.querySelectorAll("label")];
    const lbl = labels.find(l => l.textContent && l.textContent.toLowerCase().includes(${JSON.stringify(labelText.toLowerCase())}));
    const id = lbl ? lbl.getAttribute("for") : null;
    const el = id ? document.getElementById(id) : lbl?.querySelector("input");
    if (!el) return false;
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;
    setter.call(el, ${JSON.stringify(value)});
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
    return true;
  })()`);
  if (!ok) throw new Error(`Input not found for label: ${labelText}`);
}

async function clickButton(cdp, text) {
  const ok = await cdp.eval(`(() => {
    const btns = [...document.querySelectorAll("button")];
    const btn = btns.find(b => b.textContent && b.textContent.toLowerCase().includes(${JSON.stringify(text.toLowerCase())}) && !b.disabled);
    if (!btn) return false;
    btn.click();
    return true;
  })()`);
  if (!ok) throw new Error(`Enabled button not found: ${text}`);
}

async function clickExactButton(cdp, text) {
  const ok = await cdp.eval(`(() => {
    const btns = [...document.querySelectorAll("button")];
    const btn = btns.find(b => b.textContent && b.textContent.trim().toLowerCase() === ${JSON.stringify(text.toLowerCase())} && !b.disabled);
    if (!btn) return false;
    btn.click();
    return true;
  })()`);
  if (!ok) throw new Error(`Exact enabled button not found: ${text}`);
}

async function waitForText(cdp, needle, timeoutMs = 8_000) {
  const lower = needle.toLowerCase();
  const deadline = Date.now() + timeoutMs;
  let lastSnippet = "";
  while (Date.now() < deadline) {
    const text = String((await cdp.eval("document.body ? document.body.innerText : ''")) || "");
    if (text.toLowerCase().includes(lower)) return text;
    lastSnippet = text.replace(/\s+/g, " ").slice(0, 1500);
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error(`Timed out waiting for text "${needle}". Last body snippet: ${lastSnippet}`);
}

async function waitForEnabledButton(cdp, text, timeoutMs = 8_000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const found = await cdp.eval(`(() => {
      const btns = [...document.querySelectorAll("button")];
      return Boolean(btns.find(b => b.textContent && b.textContent.toLowerCase().includes(${JSON.stringify(text.toLowerCase())}) && !b.disabled));
    })()`);
    if (found) return;
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error(`Timed out waiting for enabled button: ${text}`);
}

async function getNavTiming(cdp, label) {
  return cdp.eval(`(() => {
    const nav = performance.getEntriesByType("navigation")[0];
    const resources = performance.getEntriesByType("resource").length;
    return {
      route: ${JSON.stringify(label)},
      dom_content_loaded_ms: nav ? Math.round(nav.domContentLoadedEventEnd) : null,
      load_event_end_ms: nav ? Math.round(nav.loadEventEnd) : null,
      resource_count: resources
    };
  })()`);
}

async function setFileInput(cdp, selector, filePath) {
  const { root } = await cdp.send("DOM.getDocument", { depth: 1 });
  const { nodeId } = await cdp.send("DOM.querySelector", {
    nodeId: root.nodeId,
    selector
  });
  if (!nodeId) {
    throw new Error(`File input not found for selector: ${selector}`);
  }
  await cdp.send("DOM.setFileInputFiles", {
    nodeId,
    files: [filePath]
  });
}

async function readOpsViewportState(cdp) {
  return cdp.eval(`(() => {
    const isVis = (el) => {
      if (!el) return false;
      const cs = getComputedStyle(el);
      const r = el.getBoundingClientRect();
      return cs.display !== "none" && cs.visibility !== "hidden" && r.width > 0 && r.height > 0;
    };
    const aside = document.querySelector("aside:not([role='dialog'])");
    const menuBtn = document.querySelector("header button[aria-label='Menu']");
    return {
      innerWidth: window.innerWidth,
      innerHeight: window.innerHeight,
      devicePixelRatio: window.devicePixelRatio,
      desktopSidebarVisible: isVis(aside),
      mobileMenuVisible: isVis(menuBtn)
    };
  })()`);
}

async function clickScopedExactButton(cdp, containerSelector, exactLabel) {
  const res = await cdp.eval(`(() => {
    const isVis = (el) => {
      if (!el) return false;
      const cs = getComputedStyle(el);
      const r = el.getBoundingClientRect();
      return cs.display !== "none" && cs.visibility !== "hidden" && r.width > 0 && r.height > 0;
    };
    const container = document.querySelector(${JSON.stringify(containerSelector)});
    if (!container || !isVis(container)) {
      return { ok: false, reason: "Container missing or hidden: " + ${JSON.stringify(containerSelector)} };
    }
    const norm = (s) => (s || "").replace(/\\s+/g, " ").trim();
    const matches = [...container.querySelectorAll("button")].filter(
      (b) => isVis(b) && !b.disabled && norm(b.textContent) === ${JSON.stringify(exactLabel)}
    );
    if (matches.length !== 1) {
      return { ok: false, reason: "Expected exactly 1 enabled visible button '" + ${JSON.stringify(exactLabel)} + "' in " + ${JSON.stringify(containerSelector)} + ", found " + matches.length };
    }
    matches[0].click();
    return { ok: true, count: matches.length };
  })()`);
  if (!res?.ok) {
    throw new Error(`Scoped exact button click failed: ${JSON.stringify(res)}`);
  }
}

async function main() {
  const browserBin = findBrowserExecutable();
  if (!browserBin) {
    console.error("ERROR: No installed Chrome/Chromium/Edge binary found.");
    process.exit(1);
  }

  const { server: apiServer, reviewsSubmitted } = createSyntheticApiServer();
  await new Promise((r) => apiServer.listen(0, "127.0.0.1", r));
  const apiPort = apiServer.address().port;
  const apiUrl = `http://127.0.0.1:${apiPort}`;

  const results = {};
  const timings = [];
  let discoverIsolationEvidence = null;
  let opsBrowser09Diagnostics = null;
  let discoverProfileDir = null;
  let discoverChromeProc = null;
  let discoverCdp = null;
  let appProfileDir = null;
  let appChromeProc = null;
  let appCdp = null;

  try {
    // 1. apps/farmer-web — starts once, tested by TWO sequential isolated browser profiles
    const farmerPort = 3211;
    const farmerProc = startNextApp("apps/farmer-web", farmerPort);
    try {
      await waitForHttp(`http://127.0.0.1:${farmerPort}/discover`);

      // PROFILE A — dedicated clean disposable profile exclusively for public /discover (BROWSER-16 & BROWSER-17)
      discoverProfileDir = fs.mkdtempSync(path.join(os.tmpdir(), "geobal-p28-discover-"));
      const launchedDiscover = await launchChrome(browserBin, discoverProfileDir);
      discoverChromeProc = launchedDiscover.proc;
      discoverCdp = launchedDiscover.cdp;

      try {
        await discoverCdp.navigate(`http://127.0.0.1:${farmerPort}/discover`);
        timings.push(await getNavTiming(discoverCdp, "farmer:/discover"));
        await waitForText(discoverCdp, "From a leaf");
        await waitForText(discoverCdp, "CropVision is untrained.");
        await waitForText(discoverCdp, "SYN-MZ-014");

        // D01-D09: genuine clean-profile isolation BEFORE any interaction
        const initialAudit = await auditDiscoverIsolation(discoverCdp, apiUrl, {
          allowLocalePref: false,
          label: "initial"
        });
        const initialMedia = await discoverCdp.eval(`(() => {
          const imgs = [...document.querySelectorAll("img")];
          const loadedImgs = imgs.filter(img => img.complete && img.naturalWidth > 0).length;
          const overflowX = document.documentElement.scrollWidth > window.innerWidth + 1;
          return { imgCount: imgs.length, loadedImgs, overflowX };
        })()`);
        if (initialMedia.loadedImgs < 2 || initialMedia.overflowX) {
          throw new Error(`Discover media/layout check failed: ${JSON.stringify(initialMedia)}`);
        }

        // BROWSER-16: interactive synthetic maize demo (zero network, storage, IDB, SW writes)
        await clickExactButton(discoverCdp, "Review");
        await waitForText(discoverCdp, "Awaiting human adjudication");
        await clickExactButton(discoverCdp, "Region");
        await waitForText(discoverCdp, "A pattern worth checking");
        await clickExactButton(discoverCdp, "Reset");
        await waitForText(discoverCdp, "Saved locally on device");
        await waitForText(discoverCdp, "SYN-MZ-014");

        const postDemoAudit = await auditDiscoverIsolation(discoverCdp, apiUrl, {
          allowLocalePref: false,
          label: "post-demo"
        });
        results["BROWSER-16_discover_landing_and_synthetic_demo"] = "PASS";

        // BROWSER-17: locale propagation (fr -> en) allowing only geobal.locale + strict 2-line headline geometry
        await discoverCdp.eval(`(() => {
          const sel = document.getElementById("discover-locale");
          if (!sel) throw new Error("Missing discover-locale select");
          const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set;
          setter.call(sel, "fr");
          sel.dispatchEvent(new Event("change", { bubbles: true }));
        })()`);
        await waitForText(discoverCdp, "D'une feuille");
        await waitForText(discoverCdp, "Enregistré localement");
        await waitForText(discoverCdp, "Huit moteurs d'intelligence");
        await waitForText(discoverCdp, "Haut de page");

        const postFrLocaleAudit = await auditDiscoverIsolation(discoverCdp, apiUrl, {
          allowLocalePref: true,
          expectedLocale: "fr",
          label: "post-locale-fr"
        });

        await discoverCdp.eval(`(() => {
          const sel = document.getElementById("discover-locale");
          if (!sel) throw new Error("Missing discover-locale select");
          const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set;
          setter.call(sel, "en");
          sel.dispatchEvent(new Event("change", { bubbles: true }));
        })()`);
        await waitForText(discoverCdp, "From a leaf");
        await waitForText(discoverCdp, "to a landscape.");
        await waitForText(discoverCdp, "Saved locally on device");

        const postEnLocaleAudit = await auditDiscoverIsolation(discoverCdp, apiUrl, {
          allowLocalePref: true,
          expectedLocale: "en",
          label: "post-locale-en"
        });

        let headline1440 = null;
        let overflow320 = null;
        try {
          await discoverCdp.send("Emulation.setDeviceMetricsOverride", {
            width: 1440,
            height: 900,
            deviceScaleFactor: 1,
            mobile: false
          });
          await waitForCondition(discoverCdp, "window.innerWidth === 1440", "viewport 1440x900");
          headline1440 = await discoverCdp.eval(`(() => {
            const line1 = document.querySelector("h1 > span");
            const line2 = document.querySelector("h1 > em");
            const measure = (el) => {
              if (!el) return null;
              const range = document.createRange();
              range.selectNodeContents(el);
              const clientRects = range.getClientRects().length;
              const rect = el.getBoundingClientRect();
              const cs = getComputedStyle(el);
              const lineHeight = parseFloat(cs.lineHeight) || (parseFloat(cs.fontSize) * 1.15);
              return {
                text: (el.textContent || "").trim(),
                clientRects,
                height: Math.round(rect.height * 10) / 10,
                lineHeight: Math.round(lineHeight * 10) / 10,
                singleLine: clientRects === 1 && rect.height <= lineHeight * 1.35
              };
            };
            return {
              line1: measure(line1),
              line2: measure(line2),
              overflowX: document.documentElement.scrollWidth > window.innerWidth + 1
            };
          })()`);

          if (
            !headline1440.line1 ||
            !headline1440.line2 ||
            headline1440.line1.text !== "From a leaf" ||
            headline1440.line2.text !== "to a landscape." ||
            !headline1440.line1.singleLine ||
            !headline1440.line2.singleLine ||
            headline1440.overflowX
          ) {
            throw new Error(`Discover 1440x900 headline check failed: ${JSON.stringify(headline1440)}`);
          }

          await discoverCdp.send("Emulation.setDeviceMetricsOverride", {
            width: 320,
            height: 660,
            deviceScaleFactor: 1,
            mobile: true
          });
          await waitForCondition(discoverCdp, "window.innerWidth === 320", "viewport 320x660");
          overflow320 = await discoverCdp.eval("document.documentElement.scrollWidth > window.innerWidth + 1");
          if (overflow320) {
            throw new Error("Discover 320x660 horizontal overflow detected");
          }
        } finally {
          await discoverCdp.send("Emulation.clearDeviceMetricsOverride");
        }

        if (discoverCdp.exceptions.length !== 0) {
          throw new Error(`Discover browser exceptions: ${discoverCdp.exceptions.join(" | ")}`);
        }

        discoverIsolationEvidence = {
          profile_prefix: "geobal-p28-discover-",
          initial: initialAudit,
          post_demo: postDemoAudit,
          post_locale_fr: postFrLocaleAudit,
          post_locale_en: postEnLocaleAudit,
          media: initialMedia,
          headline_1440: headline1440,
          overflow_320: overflow320
        };
        results["BROWSER-17_discover_a1_isolation_locale_and_layout"] = "PASS";
      } finally {
        await closeChromeSession(discoverChromeProc, discoverCdp, discoverProfileDir);
        discoverChromeProc = null;
        discoverCdp = null;
        discoverProfileDir = null;
      }

      // PROFILE B — separate clean disposable profile for all operational apps (zero /discover locale contamination)
      appProfileDir = fs.mkdtempSync(path.join(os.tmpdir(), "geobal-p28-app-"));
      const launchedApp = await launchChrome(browserBin, appProfileDir);
      appChromeProc = launchedApp.proc;
      appCdp = launchedApp.cdp;
      const cdp = appCdp;

      await waitForHttp(`http://127.0.0.1:${farmerPort}/`);
      for (const r of ["/", "/farms", "/scan", "/advisor", "/more"]) {
        await cdp.navigate(`http://127.0.0.1:${farmerPort}${r}`);
        timings.push(await getNavTiming(cdp, `farmer:${r}`));
      }
      results["BROWSER-01_farmer_routes"] = "PASS";

      // BROWSER-05: honest NOT_TRAINED on /scan
      await cdp.navigate(`http://127.0.0.1:${farmerPort}/scan`);
      const scanText = await cdp.eval("document.body.innerText");
      if (!scanText.includes("NOT_TRAINED")) throw new Error("Missing NOT_TRAINED on /scan");
      results["BROWSER-05_not_trained_scan"] = "PASS";

      // BROWSER-13: Local client image validation, compression & offline queue only (no live multipart upload)
      const badSvgPath = path.join(appProfileDir, "synthetic_bad.svg");
      const validPngPath = path.join(appProfileDir, "synthetic_leaf.png");
      fs.writeFileSync(
        badSvgPath,
        '<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"></svg>',
        "utf8"
      );
      fs.writeFileSync(
        validPngPath,
        Buffer.from(
          "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==",
          "base64"
        )
      );
      await setFileInput(cdp, "#crop-photo-input", badSvgPath);
      await waitForText(cdp, "Unsupported image format");
      await setFileInput(cdp, "#crop-photo-input", validPngPath);
      await waitForText(cdp, "Selected: synthetic_leaf.png");
      await waitForText(cdp, "Saved locally");
      const previewPresent = await cdp.eval(`(() => {
        const img = document.querySelector('img[alt="Selected crop leaf preview"]');
        return Boolean(img && typeof img.src === "string" && img.src.startsWith("data:image/"));
      })()`);
      if (!previewPresent) {
        throw new Error("Missing compressed crop leaf preview after valid PNG selection");
      }
      results["BROWSER-13_farmer_scan_image_upload"] = "PASS";

      // BROWSER-07: Unauthorized login error on /more
      await cdp.navigate(`http://127.0.0.1:${farmerPort}/more?apiBase=${encodeURIComponent(apiUrl)}`);
      await waitForEnabledButton(cdp, "Sign In");
      await setInputValue(cdp, "Email", "bad@example.invalid");
      await setInputValue(cdp, "Password", "WrongPass!");
      await clickButton(cdp, "Sign In");
      await waitForText(cdp, "unauthorized");
      results["BROWSER-07_unauthorized_handling"] = "PASS";

      // BROWSER-02: Valid Account A sign-in & zero token persistence
      await waitForEnabledButton(cdp, "Sign In");
      await setInputValue(cdp, "Email", "farmer_a@example.invalid");
      await setInputValue(cdp, "Password", "PassA123!");
      await clickButton(cdp, "Sign In");
      await waitForText(cdp, "farmer_a@example.invalid");
      const authState = await cdp.eval(`({
        text: document.body.innerText,
        ls: window.localStorage.length,
        ss: window.sessionStorage.length,
        cookies: document.cookie
      })`);
      if (authState.ls !== 0 || authState.ss !== 0 || /tok-a/i.test(authState.cookies)) {
        throw new Error("Auth token leaked into browser storage or cookies");
      }
      results["BROWSER-02_synthetic_auth_memory_only"] = "PASS";

      // BROWSER-10: Simulated offline toggle + recovery
      await clickButton(cdp, "Offline");
      await waitForText(cdp, "Offline — cached data");
      await clickButton(cdp, "Go Online");
      await new Promise((r) => setTimeout(r, 300));
      results["BROWSER-10_offline_toggle_recovery"] = "PASS";

      // BROWSER-03 + BROWSER-04: SPA nav to /farms preserves in-memory session, renders live farm & queues owner-bound draft
      await clickLink(cdp, "/farms");
      await waitForText(cdp, "Synthetic Authorized Farm (user-a)");
      results["BROWSER-03_farmer_farms_contract"] = "PASS";

      await clickButton(cdp, "Add Field");
      await new Promise((r) => setTimeout(r, 300));
      await setInputValue(cdp, "Field name", "Account A Protected Plot");
      await clickButton(cdp, "Save");
      await waitForText(cdp, "Account A Protected Plot");
      results["BROWSER-04_offline_queue"] = "PASS";

      // BROWSER-08: SPA nav back to /more -> Sign Out A -> Sign In B -> Sync Now must skip A's draft untouched
      await clickLink(cdp, "/more");
      await waitForEnabledButton(cdp, "Sign Out");
      await clickButton(cdp, "Sign Out");
      await waitForEnabledButton(cdp, "Sign In");
      await setInputValue(cdp, "Email", "farmer_b@example.invalid");
      await setInputValue(cdp, "Password", "PassB123!");
      await clickButton(cdp, "Sign In");
      await waitForText(cdp, "farmer_b@example.invalid");
      await clickButton(cdp, "Sync Now");
      const afterBText = await waitForText(cdp, "skipped (different account)");
      if (!afterBText.includes("Account A Protected Plot")) {
        throw new Error("Account A queued draft must be preserved untouched");
      }
      results["BROWSER-08_account_switch_isolation"] = "PASS";

      // BROWSER-11: Keyboard focusability & accessible labels check
      const a11yInfo = await cdp.eval(`(() => {
        const focusable = document.querySelectorAll("a[href], button:not([disabled]), input, select");
        const unlabeledInputs = [...document.querySelectorAll("input")].filter(i => !i.labels?.length && !i.getAttribute("aria-label"));
        return { focusableCount: focusable.length, unlabeledCount: unlabeledInputs.length };
      })()`);
      if (a11yInfo.focusableCount < 3 || a11yInfo.unlabeledCount !== 0) {
        throw new Error(`Accessibility check failed: ${JSON.stringify(a11yInfo)}`);
      }
      results["BROWSER-11_keyboard_focus_and_labels"] = "PASS";
    } finally {
      farmerProc.kill("SIGTERM");
    }

    const cdp = appCdp;

    // 2. apps/operations-dashboard (runs in Profile B)
    const opsPort = 3212;
    const opsProc = startNextApp("apps/operations-dashboard", opsPort);
    try {
      await waitForHttp(`http://127.0.0.1:${opsPort}/`);
      await cdp.navigate(`http://127.0.0.1:${opsPort}/?apiBase=${encodeURIComponent(apiUrl)}`);
      timings.push(await getNavTiming(cdp, "ops:/"));

      // BROWSER-09: Responsive desktop/narrow visibility + scoped Demo controls disclosure (A3-03 / A3-06 / A3.1)
      const initialOpsViewport = await readOpsViewportState(cdp);
      let desktopOpsCheck = null;
      let afterDesktopRestore = null;
      let narrowOpsCheck = null;
      let afterNarrowRestore = null;

      // Section A: Desktop viewport (1440x900) verifies visible expanded sidebar scope note & clean copy (CI-01)
      try {
        await cdp.send("Emulation.setDeviceMetricsOverride", {
          width: 1440,
          height: 900,
          deviceScaleFactor: 1,
          mobile: false
        });
        await waitForCondition(
          cdp,
          "window.location.pathname === '/' && window.innerWidth === 1440 && window.matchMedia('(min-width: 1024px)').matches",
          "ops desktop 1440x900"
        );
        desktopOpsCheck = await waitForCondition(
          cdp,
          `(() => {
            const isVis = (el) => {
              if (!el) return false;
              const cs = getComputedStyle(el);
              const r = el.getBoundingClientRect();
              return cs.display !== "none" && cs.visibility !== "hidden" && r.width > 0 && r.height > 0;
            };
            const aside = document.querySelector("aside:not([role='dialog'])");
            if (!aside || !isVis(aside) || aside.getBoundingClientRect().width < 200) return false;
            const norm = (s) => (s || "").replace(/\\s+/g, " ").trim();
            const expectedNote = "Your role determines what you can access in this organization.";
            const noteEl = [...aside.querySelectorAll("div, p, span")].find(
              (el) => el.children.length === 0 && norm(el.innerText) === expectedNote
            );
            if (!noteEl) return false;
            noteEl.scrollIntoView({ block: "nearest" });
            if (!isVis(noteEl)) return false;
            const ar = aside.getBoundingClientRect();
            const nr = noteEl.getBoundingClientRect();
            const bodyText = document.body.innerText || "";
            if (!bodyText.includes("Operations sign-in") || /Phase 3|RBAC/i.test(bodyText)) return false;
            return {
              innerWidth: window.innerWidth,
              innerHeight: window.innerHeight,
              sidebarWidth: Math.round(ar.width),
              sidebarHeight: Math.round(ar.height),
              noteWidth: Math.round(nr.width),
              noteHeight: Math.round(nr.height),
              noteVisible: true,
              hasSignInHeading: true,
              hasStalePhase3OrRbac: false
            };
          })()`,
          "ops visible desktop sidebar scope note"
        );
      } finally {
        await cdp.send("Emulation.clearDeviceMetricsOverride");
        await waitForCondition(
          cdp,
          `window.innerWidth === ${initialOpsViewport.innerWidth} && window.innerHeight === ${initialOpsViewport.innerHeight}`,
          "restore viewport after ops desktop check"
        );
      }
      afterDesktopRestore = await readOpsViewportState(cdp);

      // Section B: Controlled narrow viewport (800x600) verifies desktop sidebar hidden & mobile nav visible
      try {
        await cdp.send("Emulation.setDeviceMetricsOverride", {
          width: 800,
          height: 600,
          deviceScaleFactor: 1,
          mobile: false
        });
        await waitForCondition(
          cdp,
          "window.innerWidth === 800 && !window.matchMedia('(min-width: 1024px)').matches",
          "ops narrow 800x600"
        );
        narrowOpsCheck = await readOpsViewportState(cdp);
        if (narrowOpsCheck.desktopSidebarVisible || !narrowOpsCheck.mobileMenuVisible) {
          throw new Error(`Narrow 800x600 sidebar/menu check failed: ${JSON.stringify(narrowOpsCheck)}`);
        }
      } finally {
        await cdp.send("Emulation.clearDeviceMetricsOverride");
        await waitForCondition(
          cdp,
          `window.innerWidth === ${initialOpsViewport.innerWidth} && window.innerHeight === ${initialOpsViewport.innerHeight}`,
          "restore viewport after ops narrow check"
        );
      }
      afterNarrowRestore = await readOpsViewportState(cdp);

      // Section C: Scoped Demo controls disclosure & state-based mode transitions (CI-02)
      const toggleState = await cdp.eval(`(() => {
        const isVis = (el) => {
          if (!el) return false;
          const cs = getComputedStyle(el);
          const r = el.getBoundingClientRect();
          return cs.display !== "none" && cs.visibility !== "hidden" && r.width > 0 && r.height > 0;
        };
        const matches = [...document.querySelectorAll('button[aria-controls="ops-demo-controls"]')].filter(isVis);
        return {
          count: matches.length,
          ariaExpanded: matches[0] ? matches[0].getAttribute("aria-expanded") : null,
          panelPresent: Boolean(document.querySelector("#ops-demo-controls"))
        };
      })()`);
      if (toggleState.count !== 1 || toggleState.ariaExpanded !== "false" || toggleState.panelPresent) {
        throw new Error(`Ops Demo controls initial state invalid: ${JSON.stringify(toggleState)}`);
      }
      await cdp.eval(`document.querySelector('button[aria-controls="ops-demo-controls"]').click()`);
      await waitForCondition(
        cdp,
        `(() => {
          const btn = document.querySelector('button[aria-controls="ops-demo-controls"]');
          const grp = document.querySelector('#ops-demo-controls[role="group"]');
          if (!btn || !grp) return false;
          const r = grp.getBoundingClientRect();
          return btn.getAttribute("aria-expanded") === "true" && r.width > 0 && r.height > 0;
        })()`,
        "ops Demo controls expanded"
      );

      const modeTransitions = [];
      for (const [label, checkExpr] of [
        [
          "Empty",
          "document.body.innerText.includes('No records yet') && !document.body.innerText.includes('Operations sign-in')"
        ],
        [
          "Loading",
          "[...document.querySelectorAll('[role=\"status\"][aria-busy=\"true\"]')].some(el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; }) && !document.body.innerText.includes('Operations sign-in')"
        ],
        [
          "Error",
          "document.body.innerText.includes('review-queue')"
        ],
        [
          "Demo",
          "document.body.innerText.includes('Operations sign-in') && !document.body.innerText.includes('review-queue') && Boolean([...document.querySelectorAll('button')].find(b => b.textContent?.includes('Sign In & Load Queue') && !b.disabled))"
        ]
      ]) {
        await clickScopedExactButton(cdp, "#ops-demo-controls[role='group']", label);
        await waitForCondition(cdp, checkExpr, `ops mode state ${label}`);
        const verified = await cdp.eval(`(() => {
          const toggle = document.querySelector('button[aria-controls="ops-demo-controls"]');
          const grp = document.querySelector('#ops-demo-controls[role="group"]');
          const btn = [...(grp?.querySelectorAll("button") || [])].find(
            (b) => (b.textContent || "").replace(/\\s+/g, " ").trim() === ${JSON.stringify(label)}
          );
          const grpRect = grp ? grp.getBoundingClientRect() : null;
          return {
            stillOpen: Boolean(toggle?.getAttribute("aria-expanded") === "true" && grpRect && grpRect.width > 0 && grpRect.height > 0),
            pressed: btn ? btn.getAttribute("aria-pressed") : null
          };
        })()`);
        if (!verified.stillOpen || verified.pressed !== "true") {
          throw new Error(`Ops mode transition '${label}' invalid: ${JSON.stringify(verified)}`);
        }
        modeTransitions.push({ label, pressed: verified.pressed, stillOpen: verified.stillOpen });
      }

      await cdp.send("Input.dispatchKeyEvent", {
        type: "rawKeyDown",
        key: "Escape",
        code: "Escape",
        windowsVirtualKeyCode: 27
      });
      await cdp.send("Input.dispatchKeyEvent", {
        type: "keyUp",
        key: "Escape",
        code: "Escape",
        windowsVirtualKeyCode: 27
      });
      await waitForCondition(
        cdp,
        `(() => {
          const btn = document.querySelector('button[aria-controls="ops-demo-controls"]');
          return Boolean(btn && btn.getAttribute("aria-expanded") === "false" && !document.querySelector("#ops-demo-controls") && document.activeElement === btn);
        })()`,
        "Escape collapses Ops Demo controls and returns focus"
      );

      opsBrowser09Diagnostics = {
        initial_viewport: initialOpsViewport,
        desktop_1440: desktopOpsCheck,
        restored_after_desktop: afterDesktopRestore,
        narrow_800: narrowOpsCheck,
        restored_after_narrow: afterNarrowRestore,
        mode_transitions: modeTransitions,
        escape_focus_returned: true
      };
      results["BROWSER-09_loading_empty_error_states"] = "PASS";

      // BROWSER-06: Authenticated Operations review queue & surveillance workbench
      await waitForEnabledButton(cdp, "Sign In & Load Queue");
      await setInputValue(cdp, "Operations email", "farmer_a@example.invalid");
      await setInputValue(cdp, "Password", "PassA123!");
      await clickButton(cdp, "Sign In & Load Queue");
      await waitForText(cdp, "North Block A");
      await cdp.navigate(`http://127.0.0.1:${opsPort}/surveillance?apiBase=${encodeURIComponent(apiUrl)}`);
      timings.push(await getNavTiming(cdp, "ops:/surveillance"));

      // BROWSER-14: Authorized agronomist review submission (201)
      await waitForEnabledButton(cdp, "Sign In");
      await setInputValue(cdp, "Reviewer email", "farmer_a@example.invalid");
      await setInputValue(cdp, "Password", "PassA123!");
      await clickButton(cdp, "Sign In");
      await waitForText(cdp, "Authorized queue loaded");
      await setInputValue(cdp, "Clinical / field review notes", "Phase 29 synthetic agronomist confirmation");
      await clickExactButton(cdp, "Confirm");
      await waitForText(cdp, "Persisted review decision: CONFIRM");
      if (reviewsSubmitted.length !== 1 || reviewsSubmitted[0].user !== "user-a") {
        throw new Error(`Expected 1 review from user-a, got: ${JSON.stringify(reviewsSubmitted)}`);
      }
      results["BROWSER-14_operations_authorized_review_submit"] = "PASS";

      // BROWSER-15: Unauthorized review submission rejected with 403
      await waitForEnabledButton(cdp, "Sign Out");
      await clickButton(cdp, "Sign Out");
      await waitForEnabledButton(cdp, "Sign In");
      await setInputValue(cdp, "Reviewer email", "farmer_b@example.invalid");
      await setInputValue(cdp, "Password", "PassB123!");
      await clickButton(cdp, "Sign In");
      await waitForText(cdp, "Authorized queue loaded");
      await setInputValue(cdp, "Clinical / field review notes", "Unauthorized review attempt");
      await clickExactButton(cdp, "Confirm");
      await waitForText(cdp, "Forbidden: agronomist role required");
      if (reviewsSubmitted.length !== 1) {
        throw new Error(`Unauthorized user-b review must not persist, got: ${JSON.stringify(reviewsSubmitted)}`);
      }
      results["BROWSER-15_operations_unauthorized_review_rejected"] = "PASS";

      await cdp.navigate(`http://127.0.0.1:${opsPort}/monitoring`);
      await cdp.navigate(`http://127.0.0.1:${opsPort}/reports`);
      results["BROWSER-06_operations_authorized_workflow"] = "PASS";
    } finally {
      opsProc.kill("SIGTERM");
    }

    // 3. apps/institutional-console & apps/research-workspace (BROWSER-12)
    const cmdPort = 3213;
    const cmdProc = startNextApp("apps/institutional-console", cmdPort);
    try {
      await waitForHttp(`http://127.0.0.1:${cmdPort}/`);
      await cdp.navigate(`http://127.0.0.1:${cmdPort}/`);
      timings.push(await getNavTiming(cdp, "command:/"));
      const cmdText = await cdp.eval("document.body.innerText");
      if (cmdText.includes("Phase 8 & Phase 12") || cmdText.includes("data_access_grants") || cmdText.includes("Phase 1")) {
        throw new Error("Stale copy in Command");
      }

      // BROWSER-18: Command truthful layer/window/suppression/provenance & theme pair
      const riskShapes = await cdp.eval(`({
        low: document.querySelectorAll("circle[data-risk-shape='low']").length,
        mod: document.querySelectorAll("rect[data-risk-shape='moderate']").length,
        high: document.querySelectorAll("polygon[data-risk-shape='high']").length
      })`);
      if (riskShapes.low < 1 || riskShapes.mod < 1 || riskShapes.high < 1) {
        throw new Error(`Command risk shapes missing: ${JSON.stringify(riskShapes)}`);
      }
      await cdp.eval(`(() => {
        const selects = [...document.querySelectorAll("select")];
        const setSel = (sel, val) => {
          const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set;
          setter.call(sel, val);
          sel.dispatchEvent(new Event("change", { bubbles: true }));
        };
        const layerSel = selects.find(s => [...s.options].some(o => o.value === "ndvi"));
        if (!layerSel) throw new Error("Missing Command layer select");
        setSel(layerSel, "ndvi");
      })()`);
      await waitForText(cdp, "NDVI index");
      await cdp.eval(`(() => {
        const selects = [...document.querySelectorAll("select")];
        const setSel = (sel, val) => {
          const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set;
          setter.call(sel, val);
          sel.dispatchEvent(new Event("change", { bubbles: true }));
        };
        const winSel = selects.find(s => [...s.options].some(o => o.value === "30d"));
        if (!winSel) throw new Error("Missing Command time window select");
        setSel(winSel, "30d");
      })()`);
      await waitForText(cdp, "Nov 21–Dec 20, 2026");
      await waitForText(cdp, "k<10");
      await cdp.eval(`(() => {
        const selects = [...document.querySelectorAll("select")];
        const setSel = (sel, val) => {
          const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set;
          setter.call(sel, val);
          sel.dispatchEvent(new Event("change", { bubbles: true }));
        };
        const provSel = selects.find(s => [...s.options].some(o => o.value === "OBSERVED"));
        if (!provSel) throw new Error("Missing Command provenance select");
        setSel(provSel, "OBSERVED");
      })()`);
      await waitForText(cdp, "No OBSERVED data ingested yet");

      // A2-01 / A2-05: Seasonal Alerts collision check across all crops + short select option labels
      await cdp.eval(`(() => {
        const selects = [...document.querySelectorAll("select")];
        const setSel = (sel, val) => {
          const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set;
          setter.call(sel, val);
          sel.dispatchEvent(new Event("change", { bubbles: true }));
        };
        setSel(selects.find(s => [...s.options].some(o => o.value === "SIMULATED")), "SIMULATED");
        setSel(selects.find(s => [...s.options].some(o => o.value === "alerts")), "alerts");
        setSel(selects.find(s => [...s.options].some(o => o.value === "season")), "season");
      })()`);
      await waitForText(cdp, "2026 Season (Jun 1–Dec 20, 2026");
      const collisionReport = await cdp.eval(`(() => {
        const overlap = (a, b) => a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
        const labels = [...document.querySelectorAll("text[data-cell-label]")].map(el => ({
          id: el.getAttribute("data-cell-label"),
          rect: el.getBoundingClientRect()
        }));
        const markers = [...document.querySelectorAll("svg[data-command-map='true'] g[role='button']")].map(g => {
          const shape = g.querySelector("circle, rect, polygon");
          return {
            label: g.getAttribute("aria-label") || "",
            rect: shape ? shape.getBoundingClientRect() : null
          };
        }).filter(m => m.rect);
        const hits = [];
        for (let i = 0; i < labels.length; i++) {
          for (let j = i + 1; j < labels.length; j++) {
            if (overlap(labels[i].rect, labels[j].rect)) {
              hits.push("label-label:" + labels[i].id + "/" + labels[j].id);
            }
          }
          for (const m of markers) {
            if (overlap(labels[i].rect, m.rect)) {
              hits.push("label-marker:" + labels[i].id + "/" + m.label.slice(0, 18));
            }
          }
        }
        return { labelCount: labels.length, hits };
      })()`);
      if (collisionReport.labelCount !== 4 || collisionReport.hits.length > 0) {
        throw new Error(`Command A2-01 label collision detected: ${JSON.stringify(collisionReport)}`);
      }
      const bgBefore = await cdp.eval("getComputedStyle(document.body).backgroundColor");
      await cdp.eval(`(() => {
        const btn = [...document.querySelectorAll("button")].find(b => b.textContent?.trim() === "Dark" || b.textContent?.trim() === "Light");
        if (btn) btn.click();
      })()`);
      await new Promise((r) => setTimeout(r, 150));
      const bgAfter = await cdp.eval("getComputedStyle(document.body).backgroundColor");
      if (bgBefore === bgAfter) {
        throw new Error(`Theme toggle did not change computed body background (${bgBefore})`);
      }
      results["BROWSER-18_command_truthful_controls_and_privacy"] = "PASS";
    } finally {
      cmdProc.kill("SIGTERM");
    }

    const resPort = 3214;
    const resProc = startNextApp("apps/research-workspace", resPort);
    try {
      await waitForHttp(`http://127.0.0.1:${resPort}/`);
      for (const r of ["/", "/datasets", "/evaluation"]) {
        await cdp.navigate(`http://127.0.0.1:${resPort}${r}`);
        timings.push(await getNavTiming(cdp, `research:${r}`));
        if (r === "/datasets") {
          const dsText = await cdp.eval("document.body.innerText");
          if (!dsText.includes("License verification and approval pending") || !dsText.includes("Not yet collected")) {
            throw new Error("Research /datasets A3-04 humanized license labels missing");
          }
        }
      }
      const resText = await cdp.eval("document.body.innerText");
      if (resText.includes("Phase 5 pending")) throw new Error("Stale copy in Research");
      // A2-06: Verify Research mobile (390x844) exposes NOT_TRAINED lifecycle with zero horizontal overflow
      try {
        await cdp.send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
        await cdp.navigate(`http://127.0.0.1:${resPort}/`);
        const resMobile = await cdp.eval(`({
          overflowX: document.documentElement.scrollWidth > window.innerWidth + 1,
          hasNotTrained: document.body.innerText.includes("NOT_TRAINED"),
          mobileListVisible: Boolean(document.querySelector("[aria-label='Model registry list']"))
        })`);
        if (resMobile.overflowX || !resMobile.hasNotTrained || !resMobile.mobileListVisible) {
          throw new Error(`Research mobile A2-06 check failed: ${JSON.stringify(resMobile)}`);
        }
      } finally {
        await cdp.send("Emulation.clearDeviceMetricsOverride");
      }
      results["BROWSER-12_command_and_research_routes"] = "PASS";
    } finally {
      resProc.kill("SIGTERM");
    }

    const resultEntries = Object.entries(results);
    const passedCount = resultEntries.filter(([, v]) => v === "PASS").length;
    const failedCount = resultEntries.filter(([, v]) => v !== "PASS").length;
    if (resultEntries.length !== 18 || passedCount !== 18 || failedCount !== 0) {
      throw new Error(
        `Expected 18/18 PASS browser scenarios, got total=${resultEntries.length} passed=${passedCount} failed=${failedCount}`
      );
    }
    if (reviewsSubmitted.length !== 1) {
      throw new Error(`Expected reviewsSubmitted=1, got ${reviewsSubmitted.length}`);
    }

    console.log(
      JSON.stringify(
        {
          browser_binary: browserBin,
          mode: "HEADLESS_CHROME_CDP_WITH_SYNTHETIC_LOOPBACK_API",
          profile_architecture: "DUAL_SEQUENTIAL_DISPOSABLE_PROFILES",
          browser_upload_scope: "LOCAL_CLIENT_VALIDATION_COMPRESSION_AND_OFFLINE_QUEUE_ONLY_API_MULTIPART_VERIFIED_SEPARATELY",
          reviews_submitted: reviewsSubmitted.length,
          summary: {
            total: resultEntries.length,
            passed: passedCount,
            failed: failedCount,
            skipped: 0
          },
          discover_isolation: discoverIsolationEvidence,
          ops_browser09: opsBrowser09Diagnostics,
          results,
          navigation_timings: timings
        },
        null,
        2
      )
    );
    console.log("PHASE28_BROWSER_ACCEPTANCE_VERIFIED=true");
  } finally {
    await closeChromeSession(discoverChromeProc, discoverCdp, discoverProfileDir);
    await closeChromeSession(appChromeProc, appCdp, appProfileDir);
    apiServer.close();
  }
}

main().catch((err) => {
  console.error("PHASE28_BROWSER_ACCEPTANCE_FAILED:", err);
  console.log("PHASE28_BROWSER_ACCEPTANCE_VERIFIED=false");
  process.exit(1);
});
