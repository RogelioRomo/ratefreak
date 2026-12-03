// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, afterEach, expect, it, vi } from "vitest";
import { ReviewForm } from "./review-form";
import { openReviewDraft, retainReviewDrafts } from "@/shared/storage/review-drafts";
const write = vi.hoisted(() => ({ pending: false, error: null, clearError: vi.fn(), run: vi.fn() }));
vi.mock("../hooks/use-personal-write", () => ({ usePersonalWrite: () => write }));
const saved = { id: "review", mediaId: "title", body: "Published review", isSpoiler: false, updatedAt: "v2", createdAt: "v1", author: { id: "a", handle: "a", displayName: "A" } };
const draft = { body: "Private unfinished review", isSpoiler: true };
const editor = () => screen.getByLabelText("Review text");
beforeEach(() => { localStorage.clear(); write.run.mockReset(); write.run.mockResolvedValue(null); });
afterEach(() => vi.restoreAllMocks());
it("offers recovery on remount without automatically replacing the saved review", async () => {
  const view = render(<ReviewForm accountId="a" mediaId="title" saved={saved} />);
  fireEvent.change(editor(), { target: { value: draft.body } });
  fireEvent.click(screen.getByLabelText("Contains spoilers"));
  view.unmount(); render(<ReviewForm accountId="a" mediaId="title" saved={saved} />);
  expect(editor()).toHaveValue(saved.body); expect(editor()).toBeDisabled();
  fireEvent.click(await screen.findByRole("button", { name: "Restore draft" }));
  expect(editor()).toHaveValue(draft.body); expect(editor()).toBeEnabled();
  expect(screen.getByLabelText("Contains spoilers")).toBeChecked();
  expect(write.run).not.toHaveBeenCalled();
});
it("explicitly discards recovery while preserving the saved review", async () => {
  openReviewDraft("a", "title").save(draft, "review:v2");
  render(<ReviewForm accountId="a" mediaId="title" saved={saved} />);
  fireEvent.click(await screen.findByRole("button", { name: "Discard draft" }));
  expect(editor()).toHaveValue(saved.body); expect(editor()).toBeEnabled();
  expect(openReviewDraft("a", "title").read().draft).toBeNull();
});
it("explains when the saved review changed since the draft was written", async () => {
  openReviewDraft("a", "title").save(draft, "review:v1");
  render(<ReviewForm accountId="a" mediaId="title" saved={saved} />);
  expect(await screen.findByText(/saved review has changed/i)).toBeVisible();
});
it("keeps drafts on failed writes and removes them only after success", async () => {
  render(<ReviewForm accountId="a" mediaId="title" saved={null} />);
  fireEvent.change(editor(), { target: { value: draft.body } });
  fireEvent.submit(screen.getByRole("form", { name: "Review" }));
  await waitFor(() => expect(write.run).toHaveBeenCalledTimes(1));
  expect(openReviewDraft("a", "title").read().draft?.body).toBe(draft.body);
  write.run.mockResolvedValue({ value: { ...saved, ...draft } });
  fireEvent.submit(screen.getByRole("form", { name: "Review" }));
  await screen.findByText("Review saved.");
  expect(openReviewDraft("a", "title").read().draft).toBeNull();
});
it("allows editing when storage is blocked and explains recovery is unavailable", async () => {
  vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("Blocked"); });
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("Blocked"); });
  render(<ReviewForm accountId="a" mediaId="title" saved={null} />);
  fireEvent.change(editor(), { target: { value: draft.body } });
  expect(editor()).toHaveValue(draft.body);
  expect(await screen.findByText(/couldn’t save.*draft.*device/i)).toBeVisible();
});
it("cannot recreate cleared drafts from a still-mounted form", () => {
  render(<ReviewForm accountId="a" mediaId="title" saved={null} />);
  retainReviewDrafts(null);
  fireEvent.change(editor(), { target: { value: draft.body } });
  expect(openReviewDraft("a", "title").read().draft).toBeNull();
});
it("clears recovery after successful review deletion", async () => {
  render(<ReviewForm accountId="a" mediaId="title" saved={saved} />);
  fireEvent.change(editor(), { target: { value: draft.body } });
  write.run.mockResolvedValue({ value: undefined });
  fireEvent.click(screen.getByRole("button", { name: "Delete review" }));
  fireEvent.click(screen.getByRole("button", { name: "Confirm deletion" }));
  await screen.findByText("Review deleted.");
  expect(openReviewDraft("a", "title").read().draft).toBeNull();
});
it("does not claim discard succeeded when storage refuses removal", async () => {
  openReviewDraft("a", "title").save(draft, "review:v2");
  vi.spyOn(Storage.prototype, "removeItem").mockImplementation(() => { throw new Error("Blocked"); });
  render(<ReviewForm accountId="a" mediaId="title" saved={saved} />);
  fireEvent.click(await screen.findByRole("button", { name: "Discard draft" }));
  expect(await screen.findByRole("button", { name: "Restore draft" })).toBeVisible();
  expect(screen.getByText(/couldn’t remove your draft/i)).toBeVisible();
  expect(openReviewDraft("a", "title").read().draft?.body).toBe(draft.body);
});
