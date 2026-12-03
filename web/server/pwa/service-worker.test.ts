import { runInNewContext } from "node:vm";
import { expect, it, vi } from "vitest";
import { serviceWorkerSource } from "./service-worker";

function worker() {
  const handlers = new Map<string, (event: Record<string, unknown>) => void>();
  const fetch = vi.fn<(request: unknown) => Promise<Response>>(async () => new Response("Server response"));
  const claim = vi.fn(async () => {});
  const skipWaiting = vi.fn(async () => {});
  runInNewContext(serviceWorkerSource("test-release"), {
    self: {
      location: { origin: "https://ratefreak.example" },
      clients: { claim }, skipWaiting,
      addEventListener: (name: string, handler: (event: Record<string, unknown>) => void) => handlers.set(name, handler),
    },
    fetch, URL, Response,
  });
  function navigate(overrides: Record<string, unknown> = {}) {
    const respondWith = vi.fn();
    const request = { url: "https://ratefreak.example/library?q=film", method: "GET", mode: "navigate", signal: { aborted: false }, ...overrides };
    handlers.get("fetch")!({ request, respondWith });
    return { request, respondWith };
  }
  return { handlers, fetch, claim, skipWaiting, navigate };
}

it("preserves online navigation responses without caching them", async () => {
  const app = worker();
  const response = new Response("Sign in", { status: 401 });
  app.fetch.mockResolvedValue(response);
  const { request, respondWith } = app.navigate();
  expect(await respondWith.mock.calls[0][0]).toBe(response);
  expect(app.fetch).toHaveBeenCalledWith(request);
});

it("returns a self-contained recovery page for a failed deep-link navigation", async () => {
  const app = worker();
  app.fetch.mockRejectedValue(new TypeError("Network unavailable"));
  const { respondWith } = app.navigate();
  const response: Response = await respondWith.mock.calls[0][0];
  expect(response.status).toBe(503);
  expect(response.headers.get("Content-Type")).toContain("text/html");
  expect(response.headers.get("Cache-Control")).toBe("no-store");
  const html = await response.text();
  expect(html).toContain("You’re offline.");
  expect(html).toContain('href=""');
  expect(html).not.toMatch(/<(script|link|img)\b/);
  expect(html).not.toContain("library?q=film");
});

it.each([
  { url: "https://ratefreak.example/api/v1/users/me" },
  { url: "https://ratefreak.example/api/v1/auth/external/google/callback?code=secret" },
  { method: "POST" },
  { mode: "cors", url: "https://ratefreak.example/catalog?_rsc=payload" },
  { mode: "cors", url: "https://ratefreak.example/_next/static/chunk.js" },
  { mode: "cors", url: "https://ratefreak.example/api/v1/media/private/artwork/image" },
  { url: "https://another.example/library" },
])("does not intercept APIs, writes, assets or foreign origins: %j", overrides => {
  const app = worker();
  expect(app.navigate(overrides).respondWith).not.toHaveBeenCalled();
  expect(app.fetch).not.toHaveBeenCalled();
});

it("does not replace cancelled navigations with an offline page", async () => {
  const app = worker();
  const error = new DOMException("Cancelled", "AbortError");
  app.fetch.mockRejectedValue(error);
  const { respondWith } = app.navigate({ signal: { aborted: true } });
  await expect(respondWith.mock.calls[0][0]).rejects.toBe(error);
});

it("activates updates only on an explicit request and claims clients on activation", async () => {
  const app = worker();
  const waitUntil = vi.fn();
  expect(app.skipWaiting).not.toHaveBeenCalled();
  app.handlers.get("message")!({ data: { type: "UNKNOWN" }, waitUntil });
  expect(app.skipWaiting).not.toHaveBeenCalled();
  app.handlers.get("message")!({ data: { type: "ACTIVATE_UPDATE" }, waitUntil });
  expect(app.skipWaiting).toHaveBeenCalledOnce();
  app.handlers.get("activate")!({ waitUntil });
  expect(app.claim).toHaveBeenCalledOnce();
  await Promise.all(waitUntil.mock.calls.map(([promise]) => promise));
});
