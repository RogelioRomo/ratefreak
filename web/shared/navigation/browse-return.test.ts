import { expect, it } from "vitest";
import { safeBrowseReturnTo, browseDetailHref } from "./browse-return";
it.each(["/catalog", "/catalog?q=A+%26+B&type=movie&page=3", "/catalog?categoryId=b1111111-1111-1111-1111-111111111111", "/library?status=planned&q=film&sort=title&page=2", "/catalog/discover?q=film&provider=tmdb&type=movie&page=2"])("preserves validated browsing context: %s", value => {
  expect(safeBrowseReturnTo(value)).toBe(value);
});
it.each(["//evil.test", "https://evil.test/catalog", "/catalog/anything", "/library/history", "/catalog?q=a&q=b", "/catalog?next=https%3A%2F%2Fevil.test", "/catalog#fragment", "/library?sort=wrong", "/library?q=%00", "/catalog/discover?provider=wrong", "/catalog?q=%0Asecret"])("rejects unsafe or unsupported browsing context: %s", value => {
  expect(safeBrowseReturnTo(value)).toBeNull();
});
it("encodes a validated source on detail links and omits invalid sources", () => {
  expect(browseDetailHref("/catalog/title", "/library?q=A+%26+B&page=2")).toBe("/catalog/title?returnTo=%2Flibrary%3Fq%3DA%2B%2526%2BB%26page%3D2");
  expect(browseDetailHref("/catalog/title", "//evil.test")).toBe("/catalog/title");
});
