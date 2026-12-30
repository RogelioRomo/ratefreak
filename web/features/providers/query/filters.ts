import type { ProviderCapability, ProviderFilters, ProviderName } from "../interfaces/provider";
import type { DiscoveryState } from "../interfaces/discovery";
import { providerTypes, validProviderType } from "./identity";
export function availableProviders(capabilities: ProviderCapability[]): ProviderCapability[] {
  return ["tmdb", "discogs", "musicbrainz", "igdb", "openlibrary"].flatMap(name => capabilities.filter(cap => cap.name === name && cap.enabled && cap.supportedTypes.some(type => validProviderType(name, type))));
}
export function parseDiscovery(params: URLSearchParams, capabilities: ProviderCapability[]): DiscoveryState {
  const enabled = availableProviders(capabilities);
  const invalid = (error: string): DiscoveryState => ({ filters: null, submitted: false, error });
  if (!enabled.length) return invalid("No metadata providers are currently available.");
  for (const key of params.keys()) if (!["q", "provider", "type", "page", "artwork", "artist"].includes(key) || params.getAll(key).length !== 1) return invalid("Invalid discovery filters.");
  const provider = params.get("provider") ?? enabled[0].name;
  const cap = enabled.find(x => x.name === provider);
  if (!cap) return invalid("This provider is currently unavailable.");
  const type = params.get("type") ?? providerTypes[provider as ProviderName].find(t => cap.supportedTypes.includes(t))!;
  const raw = params.get("q") ?? "", page = params.get("page") ?? "1";
  const artist = params.get("artist") ?? "";
  const submitted = params.has("q") || params.has("artist");
  if (!validProviderType(provider, type) || !cap.supportedTypes.includes(type as ProviderFilters["type"]) || /[\u0000-\u001f\u007f-\u009f]/.test(raw + artist) || raw.trim().length > 200 || artist.trim().length > 200 || (params.has("artist") && provider !== "musicbrainz") || (submitted && !raw.trim() && !artist.trim()) || !/^\d+$/.test(page) || +page < 1 || +page > 500) return invalid("Invalid discovery filters.");
  const artwork = params.get("artwork");
  if (artwork !== null && (provider !== "musicbrainz" || !["only", "all"].includes(artwork))) return invalid("Invalid discovery filters.");
  return { filters: { q: raw.trim(), provider, type, page: +page, ...(provider === "musicbrainz" ? { artworkOnly: artwork !== "all", ...(artist.trim() ? { artist: artist.trim() } : {}) } : {}) } as ProviderFilters, submitted, error: null };
}
export function discoveryParams(filters: ProviderFilters): URLSearchParams {
  const params = new URLSearchParams({ q: filters.q.trim(), provider: filters.provider, type: filters.type, page: String(filters.page) });
  if (filters.provider === "musicbrainz" && filters.artist?.trim()) params.set("artist", filters.artist.trim());
  return params;
}
export function musicArtworkOnly(filters: ProviderFilters): boolean {
  return filters.provider === "musicbrainz" && (filters.type === "album" || filters.type === "song") && filters.artworkOnly !== false;
}
export function discoveryHref(filters: ProviderFilters): string {
  const params = discoveryParams(filters);
  if (filters.provider === "musicbrainz" && filters.artworkOnly === false) params.set("artwork", "all");
  return `/catalog/discover?${params}`;
}
