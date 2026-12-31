import type { CatalogFilters, CatalogSort, MediaType } from "../interfaces/catalog-filters";
export const catalogSorts = { newest: "Recently added", oldest: "Oldest added", title_asc: "Title: A–Z", title_desc: "Title: Z–A", release_newest: "Release date: newest", release_oldest: "Release date: oldest" } as const;
export const mediaTypes = { movie: "Movies", tv_show: "TV shows", album: "Albums", song: "Songs", video_game: "Video games", book: "Books", custom: "Custom items" } as const;
export const mediaLabels = { movie: "Movie", tv_show: "TV show", album: "Album", song: "Song", video_game: "Video game", book: "Book", custom: "Custom item" } as const;
export const isMediaId = (id: string) => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id);
export function submittedFilters(q: string, type: string, categoryId = "", sort = "title_asc"): CatalogFilters {
  return { q: q.trim(), type: type as MediaType | "", page: 1, pageSize: 20, ...(categoryId ? { categoryId } : {}), ...(sort !== "title_asc" ? { sort: sort as CatalogSort } : {}) };
}
export function parseFilters(params: URLSearchParams): CatalogFilters | null {
  for (const key of params.keys()) if (!["q", "type", "categoryId", "page", "pageSize", "sort"].includes(key) || params.getAll(key).length !== 1) return null;
  const sort = params.get("sort") ?? "title_asc";
  if (!Object.hasOwn(catalogSorts, sort)) return null;
  const q = params.get("q") ?? "";
  const type = params.get("type") ?? "";
  const page = params.get("page") ?? "1";
  const categoryId = params.get("categoryId") ?? "";
  if (categoryId && !isMediaId(categoryId)) return null;
  if (q.length > 200 || q.includes("\0") || (type && !Object.hasOwn(mediaTypes, type)) || !/^\d+$/.test(page) || +page < 1 || +page > 10000 || (params.has("pageSize") && params.get("pageSize") !== "20")) return null;
  return { ...submittedFilters(q, type, categoryId.toLowerCase(), sort), page: +page };
}
export function filterParams(filters: CatalogFilters, api = false): URLSearchParams {
  const params = new URLSearchParams();
  if (filters.q) params.set("q", filters.q);
  if (filters.type) params.set("type", filters.type);
  if (filters.categoryId) params.set("categoryId", filters.categoryId);
  if (filters.sort) params.set("sort", filters.sort);
  if (api || filters.page > 1) params.set("page", String(filters.page));
  if (api) params.set("pageSize", String(filters.pageSize));
  return params;
}
export function catalogHref(filters: CatalogFilters): string {
  const query = filterParams(filters).toString();
  return `/catalog${query ? `?${query}` : ""}`;
}
