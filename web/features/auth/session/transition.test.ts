// @vitest-environment jsdom
import { expect, it } from "vitest";
import { createQueryClient } from "@/shared/query/create-query-client";
import { applyIdentity, reconcileIdentity } from "./transition";

const account = { id: "a", handle: "reader", displayName: "A Reader", email: "reader@example.test", createdAt: "2026-10-30T00:00:00Z" };

it("cancels old requests, clears cached private data and seeds the new session", async () => {
  const client = createQueryClient();
  let signal!: AbortSignal;
  client.setQueryData(["private", "a"], "private data");
  const old = client.fetchQuery({ queryKey: ["late", "a"], queryFn: ({ signal: current }) => {
    signal = current;
    return new Promise(() => {});
  } }).catch(() => undefined);
  await applyIdentity(client, account);
  expect(signal.aborted).toBe(true);
  expect(client.getQueryData(["private", "a"])).toBeUndefined();
  expect(client.getQueryData(["session"])).toEqual(account);
  await old;
  await applyIdentity(client, null);
  expect(client.getQueryData(["session"])).toBeNull();
  client.clear();
});

it("clears private data on expiry or account replacement without cancelling its own session fetch", async () => {
  const client = createQueryClient();
  client.setQueryData(["session"], account);
  client.setQueryData(["private", "a"], "private data");
  await reconcileIdentity(client, null);
  expect(client.getQueryData(["private", "a"])).toBeUndefined();
  expect(client.getQueryData(["session"])).toEqual(account);
  client.clear();
});

it("keeps public requests alive during initial session discovery while clearing private state", async () => {
  const client = createQueryClient();
  let publicSignal!: AbortSignal;
  let complete!: (value: string) => void;
  const pending = client.fetchQuery({ queryKey: ["catalog", "detail", "title"], queryFn: ({ signal }) => {
    publicSignal = signal;
    return new Promise<string>(resolve => { complete = resolve; });
  } }).catch(() => "cancelled");
  client.setQueryData(["personal", "old", "review"], "private text");
  client.setQueryData(["collections", "anonymous", "detail", "id"], "viewer-sensitive data");
  await reconcileIdentity(client, account);
  expect(client.getQueryData(["collections", "anonymous", "detail", "id"])).toBeUndefined();
  expect(client.getQueryData(["personal", "old", "review"])).toBeUndefined();
  expect(publicSignal.aborted).toBe(false);
  complete("public title");
  expect(await pending).toBe("public title");
  client.clear();
});
it.each(['public-profile','connections','review-discussion','comments'])('keeps %s reads alive during initial session discovery',async root=>{
 const client=createQueryClient();let signal!:AbortSignal;let finish!:(value:string)=>void;
 const pending=client.fetchQuery({queryKey:[root,'target'],queryFn:({signal:current})=>{signal=current;return new Promise<string>(resolve=>{finish=resolve;});}}).catch(()=>'cancelled');
 await reconcileIdentity(client,account);expect(signal.aborted).toBe(false);finish('public');expect(await pending).toBe('public');client.clear();
});

it("clears review drafts on logout and rejects stale writers", async () => {
  const { openReviewDraft } = await import("@/shared/storage/review-drafts");
  const client = createQueryClient(); client.setQueryData(["session"], account);
  const draft = openReviewDraft("a", "title"); draft.save({ body: "Private", isSpoiler: false }, null);
  await applyIdentity(client, null);
  expect(openReviewDraft("a", "title").read().draft).toBeNull();
  expect(draft.save({ body: "Late private edit", isSpoiler: false }, null)).toBe(false);
  client.clear();
});
it("removes the previous account's drafts on a confirmed account replacement", async () => {
  const { openReviewDraft } = await import("@/shared/storage/review-drafts");
  const client = createQueryClient(); client.setQueryData(["session"], account);
  openReviewDraft("a", "title").save({ body: "Private", isSpoiler: false }, null);
  openReviewDraft("b", "title").save({ body: "New account draft from another tab", isSpoiler: false }, null);
  await reconcileIdentity(client, { ...account, id: "b" });
  expect(openReviewDraft("a", "title").read().draft).toBeNull();
  expect(openReviewDraft("b", "title").read().draft?.body).toBe("New account draft from another tab"); client.clear();
});
it("retains reload recovery for the initially verified account only", async () => {
  const { openReviewDraft } = await import("@/shared/storage/review-drafts");
  const client = createQueryClient();
  openReviewDraft("a", "title").save({ body: "Keep", isSpoiler: false }, null);
  openReviewDraft("b", "title").save({ body: "Remove", isSpoiler: false }, null);
  await reconcileIdentity(client, account);
  expect(openReviewDraft("a", "title").read().draft?.body).toBe("Keep");
  expect(openReviewDraft("b", "title").read().draft).toBeNull(); client.clear();
});
it("does not revoke a current editor during a routine same-account recheck", async () => {
  const { openReviewDraft } = await import("@/shared/storage/review-drafts");
  const client = createQueryClient(); client.setQueryData(["session"], account);
  const draft = openReviewDraft("a", "title"); draft.read();
  await reconcileIdentity(client, account);
  expect(draft.save({ body: "Still editing", isSpoiler: false }, null)).toBe(true); client.clear();
});
it("clears orphaned drafts when initial session discovery is anonymous", async () => {
  const { openReviewDraft } = await import("@/shared/storage/review-drafts");
  const client = createQueryClient(); openReviewDraft("a", "title").save({ body: "Private", isSpoiler: false }, null);
  await reconcileIdentity(client, null);
  expect(openReviewDraft("a", "title").read().draft).toBeNull(); client.clear();
});
