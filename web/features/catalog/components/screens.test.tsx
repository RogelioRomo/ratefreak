// @vitest-environment jsdom
import { selectValue } from "@/test/select-value";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, expect, it, vi } from "vitest";
import { CatalogScreen } from "./catalog-screen";
import { MediaDetailScreen } from "./media-detail-screen";

vi.mock("@/features/personal/components/title-activity", () => ({ TitleActivity: () => <textarea aria-label="Review draft" /> }));
vi.mock("@/features/custom-catalog/api/custom-catalog", async importOriginal => ({
  ...await importOriginal<typeof import("@/features/custom-catalog/api/custom-catalog")>(),
  getCategories: async () => ({ items: [{ id: "b1111111-1111-1111-1111-111111111111", name: "Board games", scope: "public", revision: 1 }], page: 1, pageSize: 100, totalPages:1,totalCount: 1 }),
}));
const route = vi.hoisted(() => ({ query: "", push: vi.fn() }));
vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams(route.query), useRouter: () => ({ push: route.push }) }));
const fetchMock = vi.fn<typeof fetch>();
const id = "a1111111-1111-1111-1111-111111111111";
const item = { id, type: "movie", title: "A very long title ".repeat(12), releaseDate: null, imageReference: null };
const page = { items: [item], totalPages:3,totalCount: 42, page: 1, pageSize: 20 };
function setup(child = <CatalogScreen />) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } });
  const wrapper = ({ children }: { children: React.ReactNode }) => <QueryClientProvider client={client}>{children}</QueryClientProvider>;
  return { ...render(child, { wrapper }), client };
}
beforeEach(() => { route.query = ""; route.push.mockReset(); fetchMock.mockReset(); vi.stubGlobal("fetch", fetchMock); });
it("shows loading then linked results and filter-preserving pagination", async () => {
  fetchMock.mockResolvedValue(Response.json(page));
  setup();
  expect(screen.getByRole("status")).toHaveTextContent("Loading catalog");
  expect(await screen.findByRole("link", { name: item.title.trim() })).toHaveAttribute("href", `/catalog/${id}?returnTo=%2Fcatalog`);
  expect(screen.getByText("42 titles")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: /next/i })).toHaveAttribute("href", "/catalog?page=2");
  expect(screen.getByText("Artwork unavailable")).toBeInTheDocument();
});
it("submits explicit filters and resets pagination", async () => {
  route.query = "q=old&type=movie&page=3";
  fetchMock.mockResolvedValue(Response.json(page));
  setup();
  fireEvent.change(screen.getByRole("searchbox", { name: "Title" }), { target: { value: "  A & B  " } });
  expect(screen.queryByRole("combobox", { name: "Item type" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Search catalog" }));
  expect(route.push).toHaveBeenCalledWith("/catalog?q=A+%26+B");
  expect(fetchMock).toHaveBeenCalledTimes(1);
});
it("offers categories directly and submits the selected category with the other filters", async () => {
  route.query = "q=old&type=movie&page=3";
  fetchMock.mockResolvedValue(Response.json(page));
  const view = setup();
  const category = screen.getByRole("combobox", { name: "Category" });
  await waitFor(() => expect(category.parentElement?.querySelector('option[value="b1111111-1111-1111-1111-111111111111"]')).toBeInTheDocument());
  selectValue(category, "b1111111-1111-1111-1111-111111111111");
  fireEvent.click(screen.getByRole("button", { name: "Search catalog" }));
  expect(route.push).toHaveBeenCalledWith("/catalog?q=old&categoryId=b1111111-1111-1111-1111-111111111111");
  route.query = "categoryId=b1111111-1111-1111-1111-111111111111";
  view.rerender(<CatalogScreen />);
  await waitFor(() => expect(screen.getByRole("combobox", { name: "Category" })).toHaveTextContent("Board games"));
  selectValue(screen.getByRole("combobox", { name: "Category" }), "");
  fireEvent.click(screen.getByRole("button", { name: "Search catalog" }));
  expect(route.push).toHaveBeenLastCalledWith("/catalog");
});
it("restores form inputs on URL changes and isolates a late response", async () => {
  let resolve!: (response: Response) => void;
  fetchMock.mockImplementationOnce(() => new Promise(r => { resolve = r; })).mockResolvedValue(Response.json({ ...page, items: [{ ...item, title: "New result" }] }));
  const view = setup();
  route.query = "q=new&categoryId=b1111111-1111-1111-1111-111111111111&page=2";
  view.rerender(<CatalogScreen />);
  expect(screen.getByRole("searchbox")).toHaveValue("new");
  await waitFor(() => expect(screen.getByRole("combobox", { name: "Category" })).toHaveTextContent("Board games"));
  expect(await screen.findByText("New result")).toBeInTheDocument();
  await act(async () => { resolve(Response.json(page)); });
  expect(screen.queryByText(item.title.trim())).not.toBeInTheDocument();
  expect(screen.getByRole("link", { name: /previous/i })).toHaveAttribute("href", "/catalog?q=new&categoryId=b1111111-1111-1111-1111-111111111111");
  route.query = "";
  view.rerender(<CatalogScreen />);
  expect(screen.getByRole("searchbox")).toHaveValue("");
});
it.each([
  ["", 0, "The catalog is waiting for its first title."],
  ["q=unknown", 0, "No matching titles."],
  ["q=film&page=8", 42, "This page has no titles."],
])("provides empty recovery for %s", async (query, totalCount, heading) => {
  route.query = query;
  fetchMock.mockResolvedValue(Response.json({ ...page, items: [], totalCount }));
  setup();
  expect(await screen.findByRole("heading", { name: heading })).toBeInTheDocument();
  if (query) expect(screen.getByRole("link", { name: /all titles|first page/i })).toHaveAttribute("href", query.includes("page=") ? "/catalog?q=film" : "/catalog");
});
it("does not fetch invalid URL filters", () => {
  route.query = "q=a&q=b";
  setup();
  expect(screen.getByRole("alert")).toHaveTextContent("Invalid catalog filters");
  expect(fetchMock).not.toHaveBeenCalled();
  expect(screen.getByRole("link", { name: "Reset filters" })).toHaveAttribute("href", "/catalog");
});
it.each([429, 503])("shows retryable %s and recovers", async (status) => {
  fetchMock.mockResolvedValueOnce(Response.json({ title: "Failure" }, { status })).mockResolvedValue(Response.json(page));
  setup();
  expect(await screen.findByRole("alert")).toHaveTextContent(status === 429 ? "Too many requests" : "Catalog unavailable");
  fireEvent.click(screen.getByRole("button", { name: "Retry" }));
  expect(await screen.findByText(item.title.trim())).toBeInTheDocument();
});
it("renders details with honest absent metadata and artwork", async () => {
  fetchMock.mockResolvedValue(Response.json({ ...item, description: null }));
  setup(<MediaDetailScreen id={id} />);
  expect(await screen.findByRole("heading", { level: 1, name: item.title.trim() })).toBeInTheDocument();
  expect(screen.getByText("Release date unavailable")).toBeInTheDocument();
  expect(screen.getByText("No description available yet.")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: /catalog/i })).toHaveAttribute("href", "/catalog");
});
it("credits persisted provider identities on catalog details without requesting provider capabilities", async () => {
  fetchMock.mockResolvedValue(Response.json({ ...item, description: null, externalIds: [{ provider: "tmdb", namespace: "movie", externalId: "1", externalUrl: "https://untrusted.test", lastSyncedAt: null }] }));
  setup(<MediaDetailScreen id={id} />);
  expect(await screen.findByRole("link", { name: "TMDB" })).toHaveAttribute("href", "https://www.themoviedb.org");
  expect(screen.getByRole("link", { name: "Provider credits" })).toHaveAttribute("href", "/credits");
  expect(fetchMock.mock.calls.some(([url]) => String(url).includes("/providers"))).toBe(false);
});
it.each([404, 503, 429])("handles detail %s", async (status) => {
  fetchMock.mockResolvedValue(Response.json({}, { status }));
  setup(<MediaDetailScreen id={id} />);
  expect(await screen.findByRole("heading", { name: status === 404 ? "Title not found." : status === 429 ? "Too many requests." : "Title unavailable." })).toBeInTheDocument();
  if (status !== 404) expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
});
it("rejects invalid detail IDs locally", () => {
  setup(<MediaDetailScreen id="invalid" />);
  expect(screen.getByRole("heading", { name: "Title not found." })).toBeInTheDocument();
  expect(fetchMock).not.toHaveBeenCalled();
});
it("falls back when supported artwork fails and blocks untrusted hosts", async () => {
  fetchMock.mockResolvedValue(Response.json({ ...page, items: [{ ...item, imageReference: "https://image.tmdb.org/t/p/w500/example.jpg" }, { ...item, id: "b", title: "Unsafe artwork", imageReference: "https://evil.test/track.jpg" }] }));
  setup();
  const image = await screen.findByRole("img", { name: /artwork for/i });
  expect(document.querySelector('img[src*="evil"]')).toBeNull();
  fireEvent.error(image);
  await waitFor(() => expect(screen.queryByRole("img")).not.toBeInTheDocument());
  expect(screen.getAllByText("Artwork unavailable")).toHaveLength(2);
});

it("keeps the direct Open Library cover URL in catalog results", async () => {
  const imageReference = "https://covers.openlibrary.org/b/id/12345-L.jpg?default=false";
  fetchMock.mockResolvedValue(Response.json({ ...page, items: [{ ...item, type: "book", imageReference }] }));
  setup();
  const image = await screen.findByRole("img", { name: /artwork for/i });
  expect(image).toHaveAttribute("src", imageReference);
  expect(image).not.toHaveAttribute("srcset");
});

it("keeps title content and the review editor mounted during a refresh and a recoverable failure", async () => {
  fetchMock.mockResolvedValueOnce(Response.json({ ...item, description: null }));
  const {client} = setup(<MediaDetailScreen id={id} />);
  const editor = await screen.findByLabelText("Review draft");
  fireEvent.change(editor, { target: { value: "Unsaved opinion" } });
  let resolve!: (response: Response) => void;
  fetchMock.mockImplementation(() => new Promise(r => { resolve = r; }));
  let refreshing!: Promise<void>;
  act(() => { refreshing = client.invalidateQueries({ queryKey: ["catalog"] }); });
  expect(await screen.findByText("Refreshing title…")).toBeInTheDocument();
  expect(screen.getByLabelText("Review draft")).toBe(editor);
  await act(async () => { resolve(Response.json({}, { status: 503 })); await refreshing; });
  expect((await screen.findByText("Title unavailable.")).closest('[role="alert"]')).toBeInTheDocument();
  expect(screen.getByLabelText("Review draft")).toBe(editor);
  expect(editor).toHaveValue("Unsaved opinion");
});
it.each([401,403,404])("conceals previously loaded title data after a %s response", async status => {
  fetchMock.mockResolvedValueOnce(Response.json({ ...item, description: null }));
  const {client} = setup(<MediaDetailScreen id={id} />);
  await screen.findByLabelText("Review draft");
  fetchMock.mockResolvedValue(Response.json({}, {status}));
  await act(() => client.invalidateQueries({queryKey:["catalog"]}));
  await waitFor(() => expect(screen.queryByLabelText("Review draft")).toBeNull());
  expect(screen.queryByRole("heading",{name:item.title.trim()})).toBeNull();
});

it("returns to the originating filtered library and rejects unsupported destinations", async () => {
  route.query = new URLSearchParams({ returnTo: "/library?status=planned&q=film&page=2" }).toString();
  fetchMock.mockResolvedValue(Response.json({ ...item, description: null }));
  const view = setup(<MediaDetailScreen id={id} />);
  expect(await screen.findByRole("link", { name: "Back to library" })).toHaveAttribute("href", "/library?status=planned&q=film&page=2");
  route.query = "returnTo=https%3A%2F%2Fevil.test";
  view.rerender(<MediaDetailScreen id={id} />);
  expect(screen.getByRole("link", { name: "Back to catalog" })).toHaveAttribute("href", "/catalog");
});

it.each([true, false])("uses API management permission for provider items: %s", async canManage => {
  fetchMock.mockResolvedValue(Response.json({ ...item, description: null, metadata: {}, externalIds: [], createdAt: "2026-11-08", updatedAt: "2026-11-08", provenance: "system", canManage }));
  setup(<MediaDetailScreen id={id} />);
  await screen.findByRole("heading", { name: item.title.trim() });
  if (canManage) expect(screen.getByRole("link", { name: "Manage item" })).toHaveAttribute("href", `/catalog/${id}/edit`);
  else expect(screen.queryByRole("link", { name: "Manage item" })).not.toBeInTheDocument();
});

it("changes sorting immediately and resets pagination while preserving active filters", async () => {
  route.query = "q=old&type=movie&page=3";
  fetchMock.mockResolvedValue(Response.json(page));
  setup();
  selectValue(screen.getByRole("combobox", { name: "Sort by" }), "newest");
  expect(route.push).toHaveBeenCalledWith("/catalog?q=old&type=movie&sort=newest");
});
