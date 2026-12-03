// @vitest-environment jsdom
import { beforeEach, afterEach, expect, it, vi } from "vitest";
import { openReviewDraft, retainReviewDrafts } from "./review-drafts";
const input = { body: "An unfinished thought", isSpoiler: true };
beforeEach(() => localStorage.clear());
afterEach(() => vi.restoreAllMocks());
it("recovers only the requested account and title with its saved revision", () => {
  const store = openReviewDraft("a", "one");
  expect(store.save(input, "review:revision")).toBe(true);
  expect(openReviewDraft("a", "one").read().draft).toEqual({ ...input, baseRevision: "review:revision" });
  expect(openReviewDraft("b", "one").read().draft).toBeNull();
  expect(openReviewDraft("a", "two").read().draft).toBeNull();
});
it("removes only review drafts on logout and revokes already mounted writers", () => {
  const store = openReviewDraft("a", "one"); store.save(input, null);
  localStorage.setItem("theme", "dark");
  expect(retainReviewDrafts(null)).toBe(true);
  expect(store.save(input, null)).toBe(false);
  expect(openReviewDraft("a", "one").read().draft).toBeNull();
  expect(localStorage.getItem("theme")).toBe("dark");
});
it("initial discovery retains only the verified account's drafts", () => {
  openReviewDraft("a", "one").save(input, null); openReviewDraft("b", "one").save(input, null);
  retainReviewDrafts("a");
  expect(openReviewDraft("a", "one").read().draft?.body).toBe(input.body);
  expect(openReviewDraft("b", "one").read().draft).toBeNull();
});
it("reports storage failures without throwing or claiming a successful save", () => {
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new DOMException("Quota exceeded"); });
  expect(openReviewDraft("a", "one").save(input, null)).toBe(false);
  vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new DOMException("Blocked"); });
  expect(openReviewDraft("a", "one").read()).toEqual({ draft: null, available: false });
});
it("rejects malformed, unsupported and overlong records", () => {
  const store = openReviewDraft("a", "one"); store.save(input, null);
  const key = localStorage.key(0)!;
  for (const raw of ["broken", JSON.stringify({ body: "x", isSpoiler: "yes" }), JSON.stringify({ version: 1, ...input, body: "x".repeat(10001), baseRevision: null })]) {
    localStorage.setItem(key, raw);
    expect(store.read()).toEqual({ draft: null, available: true });
    expect(localStorage.getItem(key)).toBeNull();
  }
});
it("clears a draft without persisting arbitrary extra properties", () => {
  const store = openReviewDraft("a", "one"); const extra = { ...input, password: "never-store" }; store.save(extra, null);
  expect(localStorage.getItem(localStorage.key(0)!)).not.toContain("password");
  expect(store.clear()).toBe(true); expect(store.read().draft).toBeNull();
});
it("does not overwrite or clear a newer draft from another tab", () => {
  const older = openReviewDraft("a", "one"); older.read(); older.save(input, null);
  const newer = openReviewDraft("a", "one"); newer.read(); newer.save({ ...input, body: "Newer tab" }, null);
  expect(older.clear()).toBe(false);
  expect(older.save({ ...input, body: "Older tab's next edit" }, null)).toBe(false);
  expect(openReviewDraft("a", "one").read().draft?.body).toBe("Newer tab");
});
