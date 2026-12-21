"use client";
import { ApiError } from "@/shared/api/api-error";
import { MissingState } from "@/components/ui/missing-state";
import { ReadErrorState } from "@/components/ui/read-error-state";
import type { ProviderErrorProps } from "../interfaces/error-props";
export function ProviderError({ error, onRetry }: ProviderErrorProps) {
  const status = error instanceof ApiError ? error.status : 0;
  const type = error instanceof ApiError ? error.problem?.type : undefined;
  if (status === 503 && type === "urn:ratefreak:provider-busy") return <ReadErrorState error={error} title="Search is busy." description="Another music request is finishing. Please try again shortly." onRetry={onRetry} />;
  if (status === 503 && type === "urn:ratefreak:provider-rate-limited") return <ReadErrorState error={error} title="Provider is busy." description="The provider asked us to wait before trying again." onRetry={onRetry} />;
  if (status === 404) return <MissingState headingLevel={2} title="Title not found." description="This provider could not find that title. Try another search." href="/catalog/discover" linkLabel="Back to discovery" />;
  return <ReadErrorState error={error} title={status === 404 ? "Title not found." : status === 429 ? "Too many requests." : "Provider unavailable."}
    description={status === 404 ? "This provider could not find that title. Try another search." : status === 429 || (error instanceof ApiError && error.retryAfter) ? "Please wait a moment before trying again." : status === 504 ? "The provider took too long to respond. Please try again." : "We couldn’t reach this provider. Please try again later."} onRetry={status === 404 ? undefined : onRetry} />;
}
