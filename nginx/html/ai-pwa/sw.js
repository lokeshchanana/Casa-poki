// Minimal passthrough service worker for PWA installability.
// Does not cache HTML, API, or WebSocket traffic so auth/CSRF stays fresh.
self.addEventListener("install", (event) => {
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener("fetch", (event) => {
  // Always let the network handle requests directly.
});
