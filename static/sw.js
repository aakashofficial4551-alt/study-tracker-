const CACHE_NAME = "ur-records-offline-v1";
const CORE_URLS = [
  "/",
  "/dashboard/",
  "/daily/",
  "/gym/",
  "/subjects/"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return Promise.allSettled(
        CORE_URLS.map((url) =>
          fetch(url, { credentials: "include" }).then((res) => {
            if (res && res.ok && !res.redirected) {
              return cache.put(url, res.clone());
            }
          })
        )
      );
    }).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))
      )
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") {
    return;
  }

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) {
    return;
  }

  // Page navigation requests: Network first, fallback to cached page or /dashboard/
  if (req.mode === "navigate") {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res && res.ok && !res.redirected) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(req, copy));
          }
          return res;
        })
        .catch(async () => {
          const cache = await caches.open(CACHE_NAME);
          const exact = await cache.match(req);
          if (exact) return exact;
          const dash = await cache.match("/dashboard/");
          if (dash) return dash;
          return new Response(
            "<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>UR RECORDS - Offline</title><style>body{background:#0b0b0f;color:#fff;font-family:sans-serif;padding:24px;text-align:center}button{background:#ff2e88;color:#fff;border:0;padding:12px 20px;border-radius:10px;font-weight:700;margin-top:14px}</style></head><body><h2>Offline Mode</h2><p>Saved cached data is available once online or from previously opened pages.</p><button onclick='location.reload()'>Retry</button></body></html>",
            { status: 200, headers: { "Content-Type": "text/html; charset=utf-8" } }
          );
        })
    );
    return;
  }

  // Static assets & scripts/styles: Cache first, update in background
  event.respondWith(
    caches.match(req).then((cached) => {
      const networkFetch = fetch(req)
        .then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(req, copy));
          }
          return res;
        })
        .catch(() => cached);

      return cached || networkFetch;
    })
  );
});
