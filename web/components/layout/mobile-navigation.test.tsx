// @vitest-environment jsdom
import Link from "next/link";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { MobileNavigation } from "./mobile-navigation";

const route = vi.hoisted(() => ({ pathname: "/" }));
vi.mock("next/navigation", () => ({ usePathname: () => route.pathname }));

beforeEach(() => {
  route.pathname = "/";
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
