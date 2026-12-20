"use client";
import { useSession } from "@/features/auth/hooks/use-session";
import { useQuery } from "@tanstack/react-query";
import type { ProviderFilters, ProviderIdentity } from "../interfaces/provider";
import { getProviders, getExternalSearch, getExternalMedia } from "../api/providers";
export const providerKeys = {
  capabilities: ["providers", "capabilities"] as const,
  search: (filters: ProviderFilters | null) => ["providers", "search", filters ? { q: filters.q, provider: filters.provider, type: filters.type, page: filters.page, ...(filters.provider === "musicbrainz" && filters.artist?.trim() ? { artist: filters.artist.trim() } : {}) } : null] as const,
  preview: (identity: ProviderIdentity | null) => ["providers", "preview", identity] as const,
};
export const useProviders = () => useQuery({ queryKey: providerKeys.capabilities, queryFn: ({ signal }) => getProviders(signal), retry: false });
export function useExternalSearch(filters: ProviderFilters | null) {
  const session = useSession();
  return useQuery({ queryKey: [...providerKeys.search(filters), session.account?.id], queryFn: ({ signal }) => getExternalSearch(filters!, signal), enabled: !!filters && !!session.account && !session.isLoading && !session.isTransitioning && !session.error, retry: false });
}
export function useExternalMedia(identity: ProviderIdentity | null, enabled = true) {
  const session = useSession();
  return useQuery({ queryKey: [...providerKeys.preview(identity), session.account?.id], queryFn: ({ signal }) => getExternalMedia(identity!, signal), enabled: !!identity && enabled && !!session.account && !session.isLoading && !session.isTransitioning && !session.error, retry: false });
}
