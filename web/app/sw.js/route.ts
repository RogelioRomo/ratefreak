import { buildIdentity } from "@/shared/build/identity";
import { serviceWorkerSource } from "@/server/pwa/service-worker";

export function GET() {
  return new Response(serviceWorkerSource(buildIdentity.revision), {
    headers: {
      "Content-Type": "application/javascript; charset=utf-8",
      "Cache-Control": "no-cache, no-store, must-revalidate",
      "Service-Worker-Allowed": "/",
      "X-Content-Type-Options": "nosniff",
    },
  });
}
