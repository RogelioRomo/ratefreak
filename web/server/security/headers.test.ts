import { expect, it } from "vitest";
import { securityHeaders } from "./headers";

function headers(development = false) {
  const result = new Headers();
  for (const { key, value } of securityHeaders(development)) result.set(key, value);
  return result;
}

it("restricts framing, browser features, referrers and MIME sniffing", () => {
  const policy = headers();
  expect(policy.get("X-Frame-Options")).toBe("DENY");
  expect(policy.get("X-Content-Type-Options")).toBe("nosniff");
  expect(policy.get("Referrer-Policy")).toBe("no-referrer");
  expect(policy.get("Permissions-Policy")).toContain("camera=(), microphone=(), geolocation=()");
  const csp = policy.get("Content-Security-Policy")!;
  for (const restriction of ["frame-ancestors 'none'", "object-src 'none'", "base-uri 'none'", "form-action 'self'", "script-src-attr 'none'"]) expect(csp).toContain(restriction);
  expect(csp).not.toContain("unsafe-eval");
  expect(csp).not.toContain("ws:");
  // Transport policy belongs to the TLS edge, including for portable builds.
  expect(policy.has("Strict-Transport-Security")).toBe(false);
});

it("permits cached shell scripts, local previews, artwork and same-origin workers", () => {
  const csp = headers().get("Content-Security-Policy")!;
  expect(csp).toContain("script-src 'self' 'unsafe-inline'");
  expect(csp).toContain("img-src 'self' data: blob: https://covers.openlibrary.org");
  expect(csp).toContain("https://*.archive.org");
  expect(csp).toContain("worker-src 'self'");
  expect(csp).toContain("connect-src 'self';");
});

it("allows development debugging and hot reload only in development", () => {
  const csp = headers(true).get("Content-Security-Policy")!;
  expect(csp).toContain("'unsafe-eval'");
  expect(csp).toContain("connect-src 'self' ws: wss:");
});

it("allows direct Discogs artwork only from its image CDN", () => {
  const csp = headers().get("Content-Security-Policy")!;
  const images = csp.split("; ").find(part => part.startsWith("img-src "))!;
  expect(images).toContain("https://i.discogs.com");
  expect(images).not.toContain("https://*.discogs.com");
  expect(csp).toContain("connect-src 'self';");
});
