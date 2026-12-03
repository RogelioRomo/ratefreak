import { parseFilters } from "@/features/catalog/query/filters";
import { libraryFilters } from "@/features/personal/query/filters";
import { safeDiscoveryReturnTo } from "@/features/providers/query/discovery-return-to";

/** Only known list routes and their existing filter contracts may be return destinations. */
export function safeBrowseReturnTo(value: string | null): string | null {
  if (!value || value.length > 2048 || /[\u0000-\u001f\u007f#\\]/.test(value)) return null;
  const [path, raw = ""] = value.split("?");
  const params = new URLSearchParams(raw);
  if (value.split("?").length > 2 || raw && params.toString() !== raw) return null;
  for (const entry of params.values()) if (/[\u0000-\u001f\u007f]/.test(entry)) return null;
  if (path === "/catalog") return parseFilters(params) ? value : null;
  if (path === "/library") return libraryFilters(params) ? value : null;
  return safeDiscoveryReturnTo(value);
}

export function browseDetailHref(href: string, source: string): string {
  const safe = safeBrowseReturnTo(source);
  return safe ? `${href}?${new URLSearchParams({ returnTo: safe })}` : href;
}
