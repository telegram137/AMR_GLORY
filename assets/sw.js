/* AMR GLORY service worker — enables installable app / WebAPK on Android */
const CACHE_NAME = "amr-glory-shell-v6";
const PRECACHE_URLS = [
  "/assets/manifest.webmanifest",
  "/assets/pwa-icon-192.png",
  "/assets/pwa-icon-512.png",
  "/assets/pwa-icon-maskable-512.png",
  "/assets/apple-touch-icon.png?v=5",
  "/assets/guild-emblem.png?v=5",
  "/assets/password-toggle.css",
  "/assets/password-toggle.js"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE_URLS).catch(() => {}))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  // Network first; fall back to cached static assets if offline.
  event.respondWith(
    fetch(req)
      .then((res) => {
        if (res && res.status === 200 && url.pathname.startsWith("/assets/")) {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(req, copy)).catch(() => {});
        }
        return res;
      })
      .catch(() => caches.match(req).then((hit) => hit || Response.error()))
  );
});
