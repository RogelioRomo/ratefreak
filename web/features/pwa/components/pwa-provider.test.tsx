// @vitest-environment jsdom
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { PwaProvider } from "./pwa-provider";
import { InstallControl } from "./install-control";

function setup({ standalone = false, production = true, controlled = true } = {}) {
  vi.stubEnv("NODE_ENV", production ? "production" : "development");
  vi.stubGlobal("matchMedia", () => ({ matches: standalone, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
  const serviceWorker = new EventTarget();
  const registration = Object.assign(new EventTarget(), {
    waiting: null as null | { postMessage: ReturnType<typeof vi.fn> },
    installing: null as null | (EventTarget & { state: string }),
    update: vi.fn().mockResolvedValue(undefined),
  });
  const register = vi.fn().mockResolvedValue(registration);
  Object.defineProperty(navigator, "serviceWorker", { configurable: true, value: Object.assign(serviceWorker, { register, controller: controlled ? {} : null }) });
  const reload = vi.fn();
  render(<PwaProvider reload={reload}><p>Ordinary app content</p><InstallControl /></PwaProvider>);
  return { serviceWorker, registration, register, reload };
}

beforeEach(() => { Object.defineProperty(navigator, "onLine", { configurable: true, value: true }); });

it("registers the root worker in production without the HTTP cache", async () => {
  const app = setup();
  await waitFor(() => expect(app.register).toHaveBeenCalledWith("/sw.js", { scope: "/", updateViaCache: "none" }));
  expect(screen.getByText("Ordinary app content")).toBeVisible();
});

it("leaves development browsing free of a service worker", () => {
  const app = setup({ production: false });
  expect(app.register).not.toHaveBeenCalled();
});

it("provides manual installation help when no browser prompt is available", () => {
  setup();
  fireEvent.click(screen.getByText("Install RateFreak"));
  expect(screen.getByText(/Add to Home Screen/)).toBeInTheDocument();
});

it("uses a browser install prompt only after the person chooses install", async () => {
  setup();
  const prompt = vi.fn().mockResolvedValue(undefined);
  const event = Object.assign(new Event("beforeinstallprompt", { cancelable: true }), {
    prompt, userChoice: Promise.resolve({ outcome: "dismissed" }),
  });
  act(() => { window.dispatchEvent(event); });
  expect(event.defaultPrevented).toBe(true);
  expect(prompt).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Install RateFreak" }));
  await waitFor(() => expect(prompt).toHaveBeenCalledOnce());
  await waitFor(() => expect(screen.queryByRole("button", { name: "Install RateFreak" })).toBeNull());
});

it("hides install controls in standalone mode and after installation", () => {
  setup();
  act(() => { window.dispatchEvent(new Event("appinstalled")); });
  expect(screen.queryByText("Install RateFreak")).toBeNull();
});

it("does not offer installation inside an installed app", () => {
  setup({ standalone: true });
  expect(screen.queryByText("Install RateFreak")).toBeNull();
});

it("shows a connection notice and removes it on reconnection without claiming a save succeeded", () => {
  setup();
  act(() => {
    Object.defineProperty(navigator, "onLine", { configurable: true, value: false });
    window.dispatchEvent(new Event("offline"));
  });
  expect(screen.getByRole("status")).toHaveTextContent(/offline/i);
  expect(screen.getByRole("status")).toHaveTextContent(/check.*save/i);
  act(() => {
    Object.defineProperty(navigator, "onLine", { configurable: true, value: true });
    window.dispatchEvent(new Event("online"));
  });
  expect(screen.queryByText(/You’re offline/)).toBeNull();
});

it("waits for explicit refresh before activating and never reloads a different tab", async () => {
  const app = setup();
  await waitFor(() => expect(app.register).toHaveBeenCalled());
  const postMessage = vi.fn();
  act(() => {
    app.registration.waiting = { postMessage };
    app.registration.installing = Object.assign(new EventTarget(), { state: "installed" });
    app.registration.dispatchEvent(new Event("updatefound"));
    app.registration.installing.dispatchEvent(new Event("statechange"));
  });
  expect(await screen.findByText(/Save your work before refreshing/)).toBeVisible();
  expect(postMessage).not.toHaveBeenCalled();
  expect(app.reload).not.toHaveBeenCalled();
  act(() => { app.serviceWorker.dispatchEvent(new Event("controllerchange")); });
  expect(app.reload).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Refresh app" }));
  expect(postMessage).toHaveBeenCalledWith({ type: "ACTIVATE_UPDATE" });
  act(() => { app.serviceWorker.dispatchEvent(new Event("controllerchange")); });
  expect(app.reload).toHaveBeenCalledOnce();
});

it("offers an update that was already waiting when the page opened", async () => {
  const app = setup();
  app.registration.waiting = { postMessage: vi.fn() };
  expect(await screen.findByRole("button", { name: "Refresh app" })).toBeVisible();
  expect(app.reload).not.toHaveBeenCalled();
});

it("does not announce the first worker installation as an app update", async () => {
  const app = setup({ controlled: false });
  app.registration.waiting = { postMessage: vi.fn() };
  await act(async () => {});
  act(() => {
    app.registration.installing = Object.assign(new EventTarget(), { state: "installed" });
    app.registration.dispatchEvent(new Event("updatefound"));
    app.registration.installing.dispatchEvent(new Event("statechange"));
    app.serviceWorker.dispatchEvent(new Event("controllerchange"));
  });
  expect(screen.queryByRole("button", { name: "Refresh app" })).toBeNull();
  expect(app.reload).not.toHaveBeenCalled();
});

it("cleans up browser listeners when unmounted", async () => {
  vi.stubEnv("NODE_ENV", "production");
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
  const remove = vi.spyOn(window, "removeEventListener");
  const view = render(<PwaProvider><p>Content</p></PwaProvider>);
  view.unmount();
  expect(remove).toHaveBeenCalledWith("beforeinstallprompt", expect.any(Function));
  expect(remove).toHaveBeenCalledWith("appinstalled", expect.any(Function));
});
