// @vitest-environment jsdom
import Link from "next/link";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { MobileNavigation } from "./mobile-navigation";

const notifications = vi.hoisted(() => ({ data: undefined as { unreadCount: number } | undefined, isError: false }));
const session = vi.hoisted(() => ({ account: { id: "reader" } as { id: string } | null, isTransitioning: false, isLoading: false, error: null as Error | null }));
vi.mock("@/features/auth/hooks/use-session", () => ({ useSession: () => session }));
vi.mock("@/features/notifications/hooks/use-notifications", () => ({ useNotificationCount: () => notifications }));
const route = vi.hoisted(() => ({ pathname: "/" }));
vi.mock("next/navigation", () => ({ usePathname: () => route.pathname }));

beforeEach(() => {
  route.pathname = "/";
  notifications.data = undefined; notifications.isError = false;
  session.account = { id: "reader" }; session.isTransitioning = false; session.isLoading = false; session.error = null;
  HTMLDialogElement.prototype.showModal = function () { this.setAttribute("open", ""); };
  HTMLDialogElement.prototype.close = function () { this.removeAttribute("open"); this.dispatchEvent(new Event("close")); };
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
});

it("opens the navigation and restores scrolling and trigger focus after closing", () => {
  render(<MobileNavigation><Link href="/catalog">Catalog</Link></MobileNavigation>);
  const trigger = screen.getByRole("button", { name: "More navigation options" });
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  fireEvent.click(trigger);
  const dialog = screen.getByRole("dialog", { name: "Navigation menu" });
  expect(within(dialog).getByRole("link", { name: "Catalog" })).toBeVisible();
  expect(trigger).toHaveAttribute("aria-expanded", "true");
  expect(document.body.style.overflow).toBe("hidden");
  fireEvent.click(within(dialog).getByRole("button", { name: "Close menu" }));
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(document.body.style.overflow).toBe("");
  expect(trigger).toHaveFocus();
});

it("closes on link selection and native Escape cancellation", () => {
  render(<MobileNavigation><a href="#catalog">Catalog</a></MobileNavigation>);
  const trigger = screen.getByRole("button", { name: "More navigation options" });
  fireEvent.click(trigger);
  fireEvent.click(within(screen.getByRole("dialog")).getByRole("link", { name: "Catalog" }));
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  fireEvent.click(trigger);
  fireEvent(screen.getByRole("dialog"), new Event("cancel", { cancelable: true }));
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(document.body.style.overflow).toBe("");
});

it("keeps all five mobile destinations available and marks nested routes active", () => {
  route.pathname = "/library/history";
  render(<MobileNavigation><Link href="/account">Account</Link></MobileNavigation>);
  const navigation = screen.getByRole("navigation", { name: "Quick navigation" });
  for (const [name, href] of [["Home", "/"], ["Catalog", "/catalog"], ["Library", "/library"], ["Collections", "/collections"]]) {
    expect(within(navigation).getByRole("link", { name })).toHaveAttribute("href", href);
  }
  expect(within(navigation).getByRole("link", { name: "Library" })).toHaveAttribute("aria-current", "page");
  expect(within(navigation).getByRole("button", { name: "More navigation options" })).toHaveTextContent("More");
});

it.each([[1, "1", "notification"], [7, "7", "notifications"], [120, "99+", "notifications"]])("shows %s unread notifications before opening the menu", (count, badge, noun) => {
  notifications.data = { unreadCount: Number(count) };
  render(<MobileNavigation><a href="/notifications">Notifications</a></MobileNavigation>);
  const trigger = screen.getByRole("button", { name: `More navigation options, ${count} unread ${noun}` });
  expect(within(trigger).getByText(String(badge))).toBeVisible();
  expect(screen.queryByRole("dialog")).toBeNull();
});
it("updates the badge when the shared notification count changes and hides it at zero", () => {
  notifications.data = { unreadCount: 4 };
  const view = render(<MobileNavigation>Notifications</MobileNavigation>);
  expect(screen.getByRole("button", { name: /4 unread notifications/ })).toBeVisible();
  notifications.data = { unreadCount: 0 };
  view.rerender(<MobileNavigation>Notifications</MobileNavigation>);
  expect(screen.getByRole("button", { name: "More navigation options" })).not.toHaveTextContent("4");
});
it.each(["signed out", "transitioning", "loading", "session error", "count error"])("conceals cached counts when %s", state => {
  notifications.data = { unreadCount: 8 };
  if (state === "signed out") session.account = null;
  if (state === "transitioning") session.isTransitioning = true;
  if (state === "loading") session.isLoading = true;
  if (state === "session error") session.error = new Error("Session unavailable");
  if (state === "count error") notifications.isError = true;
  render(<MobileNavigation>Notifications</MobileNavigation>);
  expect(screen.getByRole("button", { name: "More navigation options" })).not.toHaveTextContent("8");
});
