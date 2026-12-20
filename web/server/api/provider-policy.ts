import "server-only";
import { validProviderType } from "@/features/providers/query/identity";
export { providerIdentity } from "@/features/providers/query/identity";
export function validateProviderSearch(params: URLSearchParams): URLSearchParams {
  for (const key of params.keys()) if (!["q", "provider", "type", "page", "artist"].includes(key) || params.getAll(key).length !== 1) throw new Error("Invalid provider query.");
  const raw = params.get("q") ?? "", provider = params.get("provider") ?? "tmdb", type = params.get("type") ?? "", page = params.get("page") ?? "1";
  const artist = params.get("artist") ?? "";
  if ((!raw.trim() && !(provider === "musicbrainz" && artist.trim())) || raw.trim().length > 200 || artist.trim().length > 200 || /[\u0000-\u001f\u007f-\u009f]/.test(raw + artist) || (params.has("artist") && provider !== "musicbrainz") || !validProviderType(provider, type) || !/^\d+$/.test(page) || +page < 1 || +page > 500) throw new Error("Invalid provider search.");
  const result = new URLSearchParams({ q: raw.trim(), provider, type, page: String(+page) });
  if (artist.trim()) result.set("artist", artist.trim());
  return result;
}
