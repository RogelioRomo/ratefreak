import type { Query, QueryClient } from "@tanstack/react-query";
import { resetCsrfState } from "@/shared/api/csrf";
import type { AccountProfile } from "../interfaces/account-profile";
import { sessionQueryKey } from "./query-keys";
import { retainReviewDrafts } from "@/shared/storage/review-drafts";

export async function applyIdentity(client: QueryClient, account: AccountProfile | null): Promise<void> {
  const previous = client.getQueryData<AccountProfile | null>(sessionQueryKey);
  if (previous?.id !== account?.id || previous === undefined) retainReviewDrafts(account?.id ?? null);
  resetCsrfState();
  await client.cancelQueries();
  client.clear();
  client.setQueryData(sessionQueryKey, account);
}

export async function reconcileIdentity(client: QueryClient, next: AccountProfile | null): Promise<void> {
  const previous = client.getQueryData<AccountProfile | null>(sessionQueryKey);
  if (previous !== undefined && previous?.id === next?.id) return;
  retainReviewDrafts(next?.id ?? null);
  resetCsrfState();
  // Initial discovery must not cancel public title loads mounted alongside the session.
  // Private/unknown namespaces still clear; confirmed identity changes clear everything.
  const publicRoots = new Set(["catalog", "community", "providers", "public-profile", "connections", "review-discussion", "comments"]);
  const privateQueries = { predicate: (query: Query) => query.queryKey[0] !== "session" &&
    (previous !== undefined || !publicRoots.has(query.queryKey[0] as string)) };
  await client.cancelQueries(privateQueries);
  client.removeQueries(privateQueries);
}
