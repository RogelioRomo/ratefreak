import { expect, it } from "vitest";
import { parseFilters, catalogHref, submittedFilters, filterParams } from "./filters";

it("defaults to first page with twenty results", () => {
  expect(parseFilters(new URLSearchParams())).toEqual({ q: "", type: "", page: 1, pageSize: 20 });
});
it.each(["q=a&q=b", "page=-1", "page=10001", "type=podcast", "type=constructor", "type=toString", "pageSize=50", "x=y", "q=%00"])("rejects invalid URL %s", (value) => {
  expect(parseFilters(new URLSearchParams(value))).toBeNull();
});
it("normalizes filters, resets page and encodes links", () => {
  const filters = submittedFilters("  A & B  ", "album");
  expect(filters).toEqual({ q: "A & B", type: "album", page: 1, pageSize: 20 });
  expect(catalogHref({ ...filters, page: 2 })).toBe("/catalog?q=A+%26+B&type=album&page=2");
});

it("keeps category filters independent of legacy media type filters", () => {
  const categoryId = "a1111111-1111-1111-1111-111111111111";
  const filters = parseFilters(new URLSearchParams(`categoryId=${categoryId}&type=custom`));
  expect(filters).toMatchObject({ categoryId, type: "custom" });
  expect(filterParams(filters!, true).get("categoryId")).toBe(categoryId);
});

it.each(["newest", "oldest", "title_desc", "release_newest", "release_oldest"])("preserves %s sorting through pagination and API requests", sort => {
  const filters = parseFilters(new URLSearchParams({ q: "Album", sort, page: "3" }));
  expect(filters).toMatchObject({ sort, page: 3 });
  expect(filterParams(filters!, true).get("sort")).toBe(sort);
  expect(catalogHref(filters!)).toContain(`sort=${sort}&page=3`);
});
it.each(["sort=invalid", "sort=constructor", "sort=newest&sort=oldest"])("rejects invalid sorting %s", value => {
  expect(parseFilters(new URLSearchParams(value))).toBeNull();
});
