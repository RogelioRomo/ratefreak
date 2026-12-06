// @vitest-environment jsdom
import { render, screen, within } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { Providers } from "@/app/providers";
import { SessionProvider } from "@/features/auth/components/session-provider";
import { getCurrentAccount } from "@/features/auth/api/accounts";
import { AppShell } from "@/components/layout/app-shell";
import { HomeIntro } from "@/features/home/components/home-intro";
import { DemoContext } from "./demo-context";
const route = vi.hoisted(() => ({ pathname: "/" }));
vi.mock("next/navigation", () => ({ usePathname: () => route.pathname, useRouter: () => ({ replace: vi.fn() }) }));
vi.mock("@/features/auth/api/accounts", () => ({ getCurrentAccount: vi.fn().mockResolvedValue(null), logout: vi.fn() }));
beforeEach(() => {
  route.pathname = "/"; vi.clearAllMocks();
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
});
function mount(children = <HomeIntro />) {
  return render(<Providers><DemoContext value={true}><SessionProvider><AppShell>{children}</AppShell></SessionProvider></DemoContext></Providers>);
}
it("shows the read-only notice above the header and removes account entry from navigation and home", async () => {
  mount();
  const notice = await screen.findByRole("note", { name: "Read-only demo" });
  expect(notice).toHaveTextContent("This read-only demo shows sample content and a selection of RateFreak’s features.");
  expect(within(notice).getByRole("link", { name: "host your own instance" })).toHaveAttribute("href", "https://github.com/RogelioRomo/ratefreak/blob/main/docs/self-hosting.md");
  expect(notice.compareDocumentPosition(screen.getByRole("banner")) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(screen.queryByRole("link", { name: /log in|create.*account/i })).not.toBeInTheDocument();
  expect(await screen.findByRole("link", { name: /explore sample collections/i })).toHaveAttribute("href", "/collections");
  expect(getCurrentAccount).not.toHaveBeenCalled();
});
it.each(["/login", "/register", "/auth/external/register", "/reset-password", "/account", "/library", "/notifications", "/catalog/new", "/catalog/discover", "/collections/new", "/moderation"])("does not mount forms or private content at %s", async path => {
  route.pathname = path; mount(<form aria-label="Forbidden form"><input aria-label="Password" /></form>);
  expect(await screen.findByRole("heading", { name: "Explore the read-only demo." })).toBeInTheDocument();
  expect(screen.queryByRole("form", { name: "Forbidden form" })).not.toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Browse sample titles" })).toHaveAttribute("href", "/catalog");
});

it("withholds route content until capabilities succeed and offers recovery after failure", async () => {
  const fetcher = vi.fn().mockResolvedValueOnce(Response.json({}, {status:500})).mockResolvedValue(Response.json({demoMode:true}));
  vi.stubGlobal("fetch", fetcher);
  const { DemoBoundary } = await import("./demo-boundary");
  const { fireEvent } = await import("@testing-library/react");
  render(<Providers><DemoBoundary><p>Verified mode content</p></DemoBoundary></Providers>);
  expect(screen.queryByText("Verified mode content")).not.toBeInTheDocument();
  expect(await screen.findByRole("heading", {name:"Application unavailable."})).toBeInTheDocument();
  expect(screen.queryByText("Verified mode content")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", {name:"Retry"}));
  expect(await screen.findByText("Verified mode content")).toBeInTheDocument();
});
