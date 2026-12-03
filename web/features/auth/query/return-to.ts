import { safeBrowseReturnTo } from "@/shared/navigation/browse-return";
import { safeDiscoveryReturnTo } from "@/features/providers/query/discovery-return-to";
import { parseHistoryFilters, historyHref } from "@/features/personal/query/history";
import { safeStaffReturnTo } from "@/features/moderation/query/filters";
import { isMediaId } from "@/features/catalog/query/filters";
import { previewHref, providerIdentity } from "@/features/providers/query/identity";
export function safePreviewReturnTo(value: string | null): string | null {
  if (!value) return null;
  const browse = safeBrowseReturnTo(value);
  if (browse) return browse;
  if (value.includes("?") && new URLSearchParams(value.slice(value.indexOf("?") + 1)).has("returnTo")) {
    if (value.split("?").length !== 2) return null;
    const [base, raw] = value.split("?");
    const params = new URLSearchParams(raw);
    const localDetail = /^\/catalog\/[0-9a-f-]+$/.test(base) && isMediaId(base.slice(9));
    const parts = base.split("/");
    const identity = parts.length === 6 && parts[1] === "catalog" && parts[2] === "discover" ? providerIdentity(parts[3], parts[4], parts[5]) : null;
    if ((!localDetail && (!identity || previewHref(identity) !== base)) || params.toString() !== raw) return null;
    for (const key of params.keys()) if ((key !== "returnTo" && (key !== "reviewsPage" || !localDetail)) || params.getAll(key).length !== 1) return null;
    const reviewPage = params.get("reviewsPage");
    if (params.has("reviewsPage") && (!reviewPage || !/^[1-9]\d{0,4}$/.test(reviewPage) || Number(reviewPage) > 10000)) return null;
    return safeBrowseReturnTo(params.get("returnTo")) ? value : null;
  }
  if (value.startsWith("/moderation")) return safeStaffReturnTo(value);
  const paged = /^\/(reviews|catalog)\/([0-9a-f-]+)\?(page|reviewsPage)=([1-9][0-9]{0,4})$/.exec(value);
  if (paged && isMediaId(paged[2]) && Number(paged[4]) <= 10000 && paged[3] === (paged[1] === 'reviews' ? 'page' : 'reviewsPage')) return value;
  if (value.startsWith("/reviews/") && isMediaId(value.slice(9)) && value === value.toLowerCase()) return value;
  if (/^\/users\/[a-z0-9_]{3,30}$/i.test(value)) return value;
  if (value === "/collections" || value === "/collections/new") return value;
  if (value.startsWith("/collections/") && isMediaId(value.slice(13)) && value === value.toLowerCase()) return value;
  if (value === "/library") return value;
  if (value === "/library/history" || value.startsWith("/library/history?")) {
    const filters = parseHistoryFilters(new URLSearchParams(value.split("?")[1] ?? ""));
    return filters && historyHref(filters) === value ? value : null;
  }
  if (value.startsWith("/catalog/") && isMediaId(value.slice(9)) && value === value.toLowerCase()) return value;
  const discovery = safeDiscoveryReturnTo(value);
  if (discovery) return discovery;
  const parts = value.split("/");
  if (parts.length !== 6 || parts[0] !== "" || parts[1] !== "catalog" || parts[2] !== "discover") return null;
  const identity = providerIdentity(parts[3], parts[4], parts[5]);
  return identity && previewHref(identity) === value ? value : null;
}
