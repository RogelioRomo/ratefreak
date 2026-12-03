"use client";

import { useContext } from "react";
import { PwaContext } from "./pwa-context";
import styles from "./pwa.module.css";

export function InstallControl() {
  const pwa = useContext(PwaContext);
  if (!pwa || pwa.installed) return null;
  if (pwa.canPrompt) return <button className={styles.install} type="button" disabled={pwa.installing} onClick={() => { void pwa.install(); }}>{pwa.installing ? "Opening installation…" : "Install RateFreak"}</button>;
  return <details className={styles.help}>
    <summary>Install RateFreak</summary>
    <p>On iPhone or iPad, open this site in Safari, open Share, then choose <strong>Add to Home Screen</strong>. Keep Open as Web App enabled if offered.</p>
    <p>On Android or a computer, open your browser’s menu and look for Install app or Add to Home screen. Options depend on your browser.</p>
    <p>Installed or in your browser, your library and account need a connection.</p>
  </details>;
}
