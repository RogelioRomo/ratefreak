import type { NextConfig } from "next";
import { providerImageConfig } from "./shared/artwork/provider-images";
import { securityHeaders } from "./server/security/headers";

import {buildIdentity} from "./shared/build/identity";

const nextConfig: NextConfig = {
  output: "standalone",
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders(process.env.NODE_ENV === "development") }];
  },
  allowedDevOrigins: process.env.NODE_ENV === "development" && process.env.RATEFREAK_WEB_ORIGIN
    ? [new URL(process.env.RATEFREAK_WEB_ORIGIN).hostname]
    : [],
  env: {RATEFREAK_BUILD_VERSION: buildIdentity.version, RATEFREAK_BUILD_REVISION: buildIdentity.revision, RATEFREAK_BUILD_OFFICIAL: String(buildIdentity.official)},
  images: providerImageConfig,
  cacheComponents: true,
  partialPrefetching: true,
  // Installation intentionally withholds pages until its runtime check completes.
  // Validate instant navigation on explicitly opted-in segments instead.
  experimental: {
    instantInsights: { validationLevel: "manual-warning" },
    // Avoid repeated preview reloads from server module hot replacement.
    turbopackServerFastRefresh: false,
  },
};

export default nextConfig;
