// @vitest-environment jsdom
import { act, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, expect, it, vi } from "vitest";
import { ApiError } from "@/shared/api/api-error";
import { getReports } from "@/features/moderation/api/moderation";
import { AccountDetails } from "./account-details";

const session = vi.hoisted(() => ({
  account: { id: "reader", handle: "reader", displayName: "Reader", email: "reader@example.test", createdAt: "2026-01-01" },
  error: null, isLoading: false, isTransitioning: false,
}));
vi.mock("../hooks/use-session", () => ({ useSession: () => session }));
vi.mock("@/features/moderation/api/moderation", () => ({ getReports: vi.fn() }));
function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><AccountDetails /></QueryClientProvider>);
  return client;
}
beforeEach(() => { vi.mocked(getReports).mockReset(); session.isTransitioning = false; });
it("shows moderation tools only after the staff-protected endpoint allows access", async () => {
  vi.mocked(getReports).mockResolvedValue({ items: [], page: 1, pageSize: 20, totalCount: 0 });
  const client = mount();
  expect(screen.getByRole("button", { name: "Account actions" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "View public profile" })).toHaveAttribute("href", "/users/reader");
  expect(await screen.findByRole("link", { name: "Moderation tools" })).toHaveAttribute("href", "/moderation");
  vi.mocked(getReports).mockRejectedValue(new ApiError(403));
  await act(async () => { await client.invalidateQueries({ queryKey: ["staff", "reader"] }); });
  expect(screen.queryByRole("link", { name: "Moderation tools" })).toBeNull();
});
it.each([401, 403, 503])("hides moderation tools when access returns %s", async status => {
  vi.mocked(getReports).mockRejectedValue(new ApiError(status));
  const client = mount();
  await waitFor(() => expect(client.getQueryState(["staff", "reader", "account-overview-access"])?.status).toBe("error"));
  expect(screen.queryByRole("link", { name: "Moderation tools" })).toBeNull();
  expect(screen.getByRole("link", { name: "View public profile" })).toBeInTheDocument();
});
it("does not check access or expose actions during an account transition", () => {
  session.isTransitioning = true;
  mount();
  expect(getReports).not.toHaveBeenCalled();
  expect(screen.queryByRole("button", { name: "Account actions" })).toBeNull();
});
