"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { Button } from "@/components/ui/button";
import type { InstallPromptEvent } from "../interfaces/install-prompt-event";
import type { PwaProviderProps } from "../interfaces/pwa-provider-props";
import { PwaContext } from "./pwa-context";
import styles from "./pwa.module.css";

const reloadPage = () => window.location.reload();
const serverOnline = () => true;
const serverStandalone = () => false;
const isOnline = () => navigator.onLine;
const isStandalone = () => (window.matchMedia?.("(display-mode: standalone)").matches ?? false) ||
  (navigator as Navigator & { standalone?: boolean }).standalone === true;

function subscribeConnection(notify: () => void) {
  window.addEventListener("online", notify);
  window.addEventListener("offline", notify);
  return () => { window.removeEventListener("online", notify); window.removeEventListener("offline", notify); };
}

function subscribeDisplayMode(notify: () => void) {
  const media = window.matchMedia?.("(display-mode: standalone)");
  media?.addEventListener("change", notify);
  return () => media?.removeEventListener("change", notify);
}

export function PwaProvider({ children, reload = reloadPage }: PwaProviderProps) {
  const online = useSyncExternalStore(subscribeConnection, isOnline, serverOnline);
  const standalone = useSyncExternalStore(subscribeDisplayMode, isStandalone, serverStandalone);
  const [installed, setInstalled] = useState(false);
  const [prompt, setPrompt] = useState<InstallPromptEvent | null>(null);
  const [installing, setInstalling] = useState(false);
  const [updateReady, setUpdateReady] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [refreshError, setRefreshError] = useState("");
  const registration = useRef<ServiceWorkerRegistration | null>(null);
  const refreshRequested = useRef(false);

  useEffect(() => {
    const offer = (event: Event) => { event.preventDefault(); setPrompt(event as InstallPromptEvent); };
    const installed = () => { setInstalled(true); setPrompt(null); };
    window.addEventListener("beforeinstallprompt", offer);
    window.addEventListener("appinstalled", installed);
    return () => { window.removeEventListener("beforeinstallprompt", offer); window.removeEventListener("appinstalled", installed); };
  }, []);

  useEffect(() => {
    const syncChrome = () => {
      const color = getComputedStyle(document.documentElement).getPropertyValue("--background").trim();
      const meta = document.querySelector('meta[name="theme-color"]');
      if (color && meta) meta.setAttribute("content", color);
    };
    syncChrome();
    const observer = new MutationObserver(syncChrome);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (process.env.NODE_ENV !== "production" || !("serviceWorker" in navigator)) return;
    const workers = navigator.serviceWorker;
    let disposed = false;
    let controlled = !!workers.controller;
    const removals: Array<() => void> = [];
    const controllerChanged = () => {
      if (refreshRequested.current) { refreshRequested.current = false; reload(); }
      else if (controlled) setUpdateReady(true);
      controlled = true;
    };
    workers.addEventListener("controllerchange", controllerChanged);
    void workers.register("/sw.js", { scope: "/", updateViaCache: "none" }).then(result => {
      if (disposed) return;
      registration.current = result;
      if (result.waiting && workers.controller) setUpdateReady(true);
      const inspectInstalling = () => {
        const worker = result.installing;
        if (!worker) return;
        const changed = () => { if (worker.state === "installed" && result.waiting && workers.controller) setUpdateReady(true); };
        worker.addEventListener("statechange", changed);
        removals.push(() => worker.removeEventListener("statechange", changed));
        changed();
      };
      inspectInstalling();
      result.addEventListener("updatefound", inspectInstalling);
      removals.push(() => result.removeEventListener("updatefound", inspectInstalling));
      const check = () => { if (document.visibilityState === "visible") void result.update().catch(() => {}); };
      document.addEventListener("visibilitychange", check);
      removals.push(() => document.removeEventListener("visibilitychange", check));
    }).catch(() => { /* Installation is optional; ordinary browsing remains available. */ });
    return () => {
      disposed = true;
      workers.removeEventListener("controllerchange", controllerChanged);
      removals.forEach(remove => remove());
    };
  }, [reload]);

  useEffect(() => {
    if (!refreshing) return;
    const timeout = window.setTimeout(() => {
      refreshRequested.current = false;
      setRefreshing(false);
      setRefreshError("The update isn’t ready yet. Please try refreshing again.");
    }, 10_000);
    return () => window.clearTimeout(timeout);
  }, [refreshing]);

  async function install() {
    if (!prompt || installing) return;
    setInstalling(true);
    try {
      await prompt.prompt();
      const choice = await prompt.userChoice;
      if (choice.outcome === "accepted") setInstalled(true);
    } catch { /* Fall back to the browser’s manual installation instructions. */ }
    finally { setPrompt(null); setInstalling(false); }
  }

  function refresh() {
    const waiting = registration.current?.waiting;
    if (!waiting) { reload(); return; }
    setRefreshError(""); setRefreshing(true); refreshRequested.current = true;
    waiting.postMessage({ type: "ACTIVATE_UPDATE" });
  }

  return <PwaContext.Provider value={{ installed: installed || standalone, canPrompt: !!prompt, installing, install }}>
    {(!online || updateReady) && <div className={styles.notices}>
      {!online && <p className={styles.notice} role="status">You’re offline. Reconnect to load pages or save changes. Check any interrupted save before trying again.</p>}
      {updateReady && <section className={styles.update} aria-label="App update">
        <p role="status">A new version of RateFreak is ready. Save your work before refreshing.</p>
        <Button variant="secondary" disabled={refreshing || !online} onClick={refresh}>{refreshing ? "Refreshing…" : "Refresh app"}</Button>
        {refreshError && <p role="alert">{refreshError}</p>}
      </section>}
    </div>}
    {children}
  </PwaContext.Provider>;
}
