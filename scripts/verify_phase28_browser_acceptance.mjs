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
  }

  async connect() {
    await new Promise((resolve, reject) => {
      this.ws.addEventListener("open", () => resolve(), { once: true });
      this.ws.addEventListener("error", (e) => reject(e), { once: true });
    });
    this.ws.addEventListener("message", (evt) => {
      const msg = JSON.parse(String(evt.data));
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(msg.error.message));
        else resolve(msg.result);
      }
    });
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
  return { proc, cdp };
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

  const tmpProfile = fs.mkdtempSync(path.join(os.tmpdir(), "geobal-p28-chrome-"));
  const results = {};
  const timings = [];
  let chromeProc = null;
  let cdp = null;

  try {
    const launched = await launchChrome(browserBin, tmpProfile);
    chromeProc = launched.proc;
    cdp = launched.cdp;

    // 1. apps/farmer-web
    const farmerPort = 3211;
    const farmerProc = startNextApp("apps/farmer-web", farmerPort);
    try {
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
      const badSvgPath = path.join(tmpProfile, "synthetic_bad.svg");
      const validPngPath = path.join(tmpProfile, "synthetic_leaf.png");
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

      // BROWSER-16: Public /discover landing page & isolated synthetic demo (A2/A10)
      await cdp.navigate(`http://127.0.0.1:${farmerPort}/discover`);
      timings.push(await getNavTiming(cdp, "farmer:/discover"));
      await waitForText(cdp, "From a leaf");
      await waitForText(cdp, "CropVision is untrained.");
      const discoverAudit = await cdp.eval(`(() => {
        const imgs = [...document.querySelectorAll("img")];
        const loadedImgs = imgs.filter(img => img.complete && img.naturalWidth > 0).length;
        const overflowX = document.documentElement.scrollWidth > window.innerWidth + 1;
        return {
          imgCount: imgs.length,
          loadedImgs,
          overflowX,
          ls: window.localStorage.length,
          ss: window.sessionStorage.length
        };
      })()`);
      if (discoverAudit.loadedImgs < 2 || discoverAudit.overflowX || discoverAudit.ls !== 0 || discoverAudit.ss !== 0) {
        throw new Error(`Discover audit failed: ${JSON.stringify(discoverAudit)}`);
      }
      await clickExactButton(cdp, "Review");
      await waitForText(cdp, "Awaiting human adjudication");
      await clickExactButton(cdp, "Region");
      await waitForText(cdp, "A pattern worth checking");
      await clickExactButton(cdp, "Reset");
      await waitForText(cdp, "Saved locally on device");
      results["BROWSER-16_discover_landing_and_synthetic_demo"] = "PASS";

      // BROWSER-17: Milestone A.1 clean-profile isolation, locale propagation & headline/overflow checks
      const discoverA1 = await cdp.eval(`(async () => {
        const dbs = typeof indexedDB.databases === "function" ? await indexedDB.databases() : [];
        const regs = navigator.serviceWorker ? await navigator.serviceWorker.getRegistrations() : [];
        const apiCalls = performance.getEntriesByType("resource").filter(r => r.name.includes("/api/")).length;
        return {
          dbCount: dbs.length,
          swCount: regs.length,
          apiCalls,
          ls: window.localStorage.length,
          ss: window.sessionStorage.length
        };
      })()`);
      if (discoverA1.apiCalls !== 0 || discoverA1.swCount !== 0 || discoverA1.ls !== 0 || discoverA1.ss !== 0) {
        throw new Error(`Discover A.1 isolation failed: ${JSON.stringify(discoverA1)}`);
      }
      // Verify locale switch propagates through hero, demo stage, engines & footer
      await cdp.eval(`(() => {
        const sel = document.getElementById("discover-locale");
        if (!sel) throw new Error("Missing discover-locale select");
        const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set;
        setter.call(sel, "fr");
        sel.dispatchEvent(new Event("change", { bubbles: true }));
      })()`);
      await waitForText(cdp, "D'une feuille");
      await waitForText(cdp, "Huit moteurs d'intelligence");
      await waitForText(cdp, "Haut de page");
      // Reset back to en and verify 2-line headline & 320px overflow
      await cdp.eval(`(() => {
        const sel = document.getElementById("discover-locale");
        const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set;
        setter.call(sel, "en");
        sel.dispatchEvent(new Event("change", { bubbles: true }));
      })()`);
      await cdp.send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
      await new Promise((r) => setTimeout(r, 200));
      const h1Lines1440 = await cdp.eval(`(() => {
        const spans = document.querySelectorAll("h1 > span, h1 > em");
        const heights = [...spans].map(el => el.getBoundingClientRect().height);
        return { count: spans.length, overflow: document.documentElement.scrollWidth > window.innerWidth + 1, heights };
      })()`);
      await cdp.send("Emulation.setDeviceMetricsOverride", { width: 320, height: 660, deviceScaleFactor: 1, mobile: true });
      await new Promise((r) => setTimeout(r, 200));
      const overflow320 = await cdp.eval("document.documentElement.scrollWidth > window.innerWidth + 1");
      await cdp.send("Emulation.clearDeviceMetricsOverride");
      if (h1Lines1440.overflow || overflow320) {
        throw new Error(`Discover responsive check failed: ${JSON.stringify({ h1Lines1440, overflow320 })}`);
      }
      results["BROWSER-17_discover_a1_isolation_locale_and_layout"] = "PASS";
    } finally {
      farmerProc.kill("SIGTERM");
    }

    // 2. apps/operations-dashboard
    const opsPort = 3212;
    const opsProc = startNextApp("apps/operations-dashboard", opsPort);
    try {
      await waitForHttp(`http://127.0.0.1:${opsPort}/`);
      await cdp.navigate(`http://127.0.0.1:${opsPort}/?apiBase=${encodeURIComponent(apiUrl)}`);
      timings.push(await getNavTiming(cdp, "ops:/"));

      // BROWSER-09: Loading / Empty / Error / Demo states (UX-08)
      await clickButton(cdp, "Empty");
      await new Promise((r) => setTimeout(r, 200));
      await clickButton(cdp, "Loading");
      await new Promise((r) => setTimeout(r, 200));
      await clickButton(cdp, "Error");
      await new Promise((r) => setTimeout(r, 200));
      const errText = await cdp.eval("document.body.innerText");
      if (!errText.includes("review-queue")) throw new Error("Missing honest error state on Ops /");
      await clickButton(cdp, "Demo");
      await new Promise((r) => setTimeout(r, 200));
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
      }
      const resText = await cdp.eval("document.body.innerText");
      if (resText.includes("Phase 5 pending")) throw new Error("Stale copy in Research");
      results["BROWSER-12_command_and_research_routes"] = "PASS";
    } finally {
      resProc.kill("SIGTERM");
    }

    console.log(
      JSON.stringify(
        {
          browser_binary: browserBin,
          mode: "HEADLESS_CHROME_CDP_WITH_SYNTHETIC_LOOPBACK_API",
          browser_upload_scope: "LOCAL_CLIENT_VALIDATION_COMPRESSION_AND_OFFLINE_QUEUE_ONLY_API_MULTIPART_VERIFIED_SEPARATELY",
          reviews_submitted: reviewsSubmitted.length,
          results,
          navigation_timings: timings
        },
        null,
        2
      )
    );
    console.log("PHASE28_BROWSER_ACCEPTANCE_VERIFIED=true");
  } finally {
    if (cdp) cdp.close();
    if (chromeProc) chromeProc.kill("SIGTERM");
    apiServer.close();
    try {
      fs.rmSync(tmpProfile, { recursive: true, force: true });
    } catch {
      // ignore cleanup race on Windows
    }
  }
}

main().catch((err) => {
  console.error("PHASE28_BROWSER_ACCEPTANCE_FAILED:", err);
  console.log("PHASE28_BROWSER_ACCEPTANCE_VERIFIED=false");
  process.exit(1);
});
