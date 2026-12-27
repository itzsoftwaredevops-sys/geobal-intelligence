/* GEOBAL FARMER Service Worker (Phase 28 — Hardened Cache Isolation & Scientific Honesty) */

const CACHE_PREFIX = "geobal-farmer-";
const SHELL_CACHE = "geobal-farmer-shell-v2";
const KB_CACHE = "geobal-farmer-kb-v2";
const SHELL_ASSETS = [
  "/",
  "/farms",
  "/scan",
  "/advisor",
  "/more",
  "/manifest.json",
  "/icons/geobal-icon.svg"
];

function isCacheablePublicResponse(res) {
  if (!res || !res.ok) return false;
  const cc = (res.headers.get("cache-control") || "").toLowerCase();
  if (cc.includes("no-store") || cc.includes("private")) return false;
  const vary = (res.headers.get("vary") || "").toLowerCase();
  if (vary.includes("authorization")) return false;
  if (res.headers.has("set-cookie")) return false;
  return true;
}

async function clearGeobalRuntimeCaches() {
  const keys = await caches.keys();
  await Promise.all(
    keys
      .filter((key) => key.startsWith(CACHE_PREFIX))
      .map((key) => caches.delete(key))
  );
  const shell = await caches.open(SHELL_CACHE);
  await shell.addAll(SHELL_ASSETS).catch(() => undefined);
}

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(SHELL_CACHE)
      .then((cache) => cache.addAll(SHELL_ASSETS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter(
              (key) =>
                key.startsWith(CACHE_PREFIX) && key !== SHELL_CACHE && key !== KB_CACHE
            )
            .map((key) => caches.delete(key))
        )
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") {
    return;
  }

  const url = new URL(req.url);

  // Never cache authentication endpoints or requests carrying Authorization credentials.
  if (url.pathname.startsWith("/api/v1/auth/") || req.headers.has("authorization")) {
    return;
  }

  // Never present stale live weather or satellite API responses as current.
  if (url.pathname.startsWith("/api/v1/climate/") || url.pathname.startsWith("/api/v1/geo/")) {
    event.respondWith(
      fetch(req).catch(
        () =>
          new Response(
            JSON.stringify({
              error: {
                code: "OFFLINE_LIVE_DATA_UNAVAILABLE",
                message:
                  "Device is offline. Live weather and satellite layers are unavailable and cannot be shown as current.",
                request_id: "offline-sw",
                timestamp: new Date().toISOString()
              }
            }),
            {
              status: 503,
              headers: { "Content-Type": "application/json", "Cache-Control": "no-store" }
            }
          )
      )
    );
    return;
  }

  // Network-first with cache fallback ONLY for genuinely public offline knowledge packs.
  if (url.pathname.startsWith("/api/v1/advisor/knowledge-base/offline-pack")) {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (!req.headers.has("authorization") && isCacheablePublicResponse(res)) {
            const copy = res.clone();
            caches.open(KB_CACHE).then((cache) => cache.put(req, copy));
          }
          return res;
        })
        .catch(() => caches.match(req).then((hit) => hit || Response.error()))
    );
    return;
  }

  // Never cache any other /api/ endpoint in shell or runtime caches (NET-08 / privacy safety).
  if (url.pathname.startsWith("/api/")) {
    return;
  }

  // App shell navigations: network-first, falling back to cached route or root shell.
  if (req.mode === "navigate") {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (!req.headers.has("authorization") && isCacheablePublicResponse(res)) {
            const copy = res.clone();
            caches.open(SHELL_CACHE).then((cache) => cache.put(req, copy));
          }
          return res;
        })
        .catch(() =>
          caches
            .match(req)
            .then((cached) => cached || caches.match("/") || Response.error())
        )
    );
    return;
  }

  // Same-origin static assets: stale-while-revalidate.
  if (url.origin === self.location.origin) {
    event.respondWith(
      caches.match(req).then((cached) => {
        const networkPromise = fetch(req)
          .then((res) => {
            if (!req.headers.has("authorization") && isCacheablePublicResponse(res)) {
              const copy = res.clone();
              caches.open(SHELL_CACHE).then((cache) => cache.put(req, copy));
            }
            return res;
          })
          .catch(() => cached || Response.error());
        return cached || networkPromise;
      })
    );
  }
});

self.addEventListener("sync", (event) => {
  if (event.tag === "geobal-offline-sync") {
    event.waitUntil(
      self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((clients) => {
        clients.forEach((client) => {
          client.postMessage({ type: "GEOBAL_TRIGGER_SYNC" });
        });
      })
    );
  }
});

self.addEventListener("message", (event) => {
  if (!event.data || typeof event.data !== "object") {
    return;
  }
  if (event.data.type === "SKIP_WAITING") {
    self.skipWaiting();
  }
  if (event.data.type === "GEOBAL_LOGOUT" || event.data.type === "GEOBAL_CLEAR_PRIVATE_STATE") {
    event.waitUntil(clearGeobalRuntimeCaches());
  }
});
