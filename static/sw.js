const SHELL_CACHE = "volleymaster-shell-v5";
const PAGE_CACHE = "volleymaster-pages-v5";
const RESOURCE_CACHE = "volleymaster-resources-v5";
const CURRENT_CACHES = new Set([SHELL_CACHE, PAGE_CACHE, RESOURCE_CACHE]);
const APP_SHELL = [
  "/",
  "/static/style.css?v=30",
  "/static/script.js?v=29",
  "/static/history.js?v=1",
  "/static/confetti.js?v=1.9.3",
  "/static/manifest.json",
  "/static/icons/volleyball-192.png",
  "/static/icons/volleyball-512.png",
];
const CACHED_RESOURCE_LIMIT = 48;
const RESOURCE_DESTINATIONS = new Set(["style", "script", "image", "font"]);

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(SHELL_CACHE)
      .then((cache) => cache.addAll(APP_SHELL))
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((cacheNames) => Promise.all(
        cacheNames
          .filter((cacheName) => cacheName.startsWith("volleymaster-") && !CURRENT_CACHES.has(cacheName))
          .map((cacheName) => caches.delete(cacheName)),
      ))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") {
    return;
  }

  if (request.mode === "navigate") {
    const navigationUpdate = fetch(request).then(async (response) => {
      if (response.ok && response.type === "basic") {
        const pageCache = await caches.open(PAGE_CACHE);
        await pageCache.put(request, response.clone());
      }
      return response;
    });

    event.waitUntil(navigationUpdate.then(() => undefined).catch(() => undefined));
    event.respondWith(
      navigationUpdate.catch(async () => {
        const cachedPage = await caches.match(request);
        if (cachedPage) {
          return cachedPage;
        }
        return (await caches.match("/")) || new Response("VolleyMaster is offline.", {
          status: 503,
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        });
      }),
    );
    return;
  }

  if (!RESOURCE_DESTINATIONS.has(request.destination)) {
    return;
  }

  const resourceCachePromise = caches.open(RESOURCE_CACHE);
  const resourceUpdate = fetch(request).then(async (response) => {
    if (response.ok || response.type === "opaque") {
      const resourceCache = await resourceCachePromise;
      await resourceCache.put(request, response.clone());
      await trimResourceCache(resourceCache);
    }
    return response;
  });

  event.waitUntil(resourceUpdate.then(() => undefined).catch(() => undefined));
  event.respondWith(
    resourceCachePromise
      .then((resourceCache) => resourceCache.match(request))
      .then((cachedResource) => cachedResource || resourceUpdate)
      .catch(() => resourceUpdate),
  );
});

async function trimResourceCache(cache) {
  const requests = await cache.keys();
  const excessCount = requests.length - CACHED_RESOURCE_LIMIT;
  if (excessCount > 0) {
    await Promise.all(requests.slice(0, excessCount).map((request) => cache.delete(request)));
  }
}
