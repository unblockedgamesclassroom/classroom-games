// Minimal pass-through service worker for the self-hosted Soccer Random build.
// (Construct 3 registers sw.js for offline caching; no offline cache is used here.)
self.addEventListener("install", (e) => { self.skipWaiting(); });
self.addEventListener("activate", (e) => { self.clients.claim(); });
self.addEventListener("fetch", (e) => {});
