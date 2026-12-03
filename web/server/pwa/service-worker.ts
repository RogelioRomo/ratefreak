import { offlineDocument } from "./offline-document";

export function serviceWorkerSource(revision: string): string {
  return `// RateFreak ${JSON.stringify(revision)}
const offlineDocument = ${JSON.stringify(offlineDocument)};
self.addEventListener("activate", event => {
  event.waitUntil(self.clients.claim());
});
self.addEventListener("message", event => {
  if (event.data?.type === "ACTIVATE_UPDATE") event.waitUntil(self.skipWaiting());
});
self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || request.mode !== "navigate" ||
      url.origin !== self.location.origin || url.pathname === "/api" ||
      url.pathname.startsWith("/api/")) return;
  event.respondWith(fetch(request).catch(error => {
    if (request.signal.aborted) throw error;
    return new Response(offlineDocument, {
      status: 503,
      headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" }
    });
  }));
});
`;
}
