// v3.4.7: Refresh the session-bound public offline viewer. Saved QR images stay in tab-scoped sessionStorage.
const cacheName = "lezdezhet-offline-v1";
self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(cacheName)
      .then((cache) =>
        cache.add(new Request("/offline.html", { cache: "reload" })),
      ),
  );
});
self.addEventListener("activate", (event) =>
  event.waitUntil(self.clients.claim()),
);
self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (
    request.mode !== "navigate" ||
    request.method !== "GET" ||
    new URL(request.url).pathname !== "/"
  )
    return;
  event.respondWith(
    fetch(request).catch(() => caches.match("/offline.html", { cacheName })),
  );
});
