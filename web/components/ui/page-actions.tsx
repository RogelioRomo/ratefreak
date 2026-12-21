"use client";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { IconPlus } from "@tabler/icons-react";
import styles from "./page-actions.module.css";

export function PageActions({ children, label = "Page actions" }: { children: ReactNode; label?: string }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const id = useId();
  useEffect(() => {
    if (!open) return;
    const dismiss = (event: PointerEvent) => { if (!root.current?.contains(event.target as Node)) setOpen(false); };
    document.addEventListener("pointerdown", dismiss);
    return () => document.removeEventListener("pointerdown", dismiss);
  }, [open]);
  return <div ref={root} className={styles.root} onKeyDown={event => {
    if (event.key === "Escape" && open) { setOpen(false); button.current?.focus(); }
  }}>
    <button ref={button} className={styles.toggle} aria-label={label} aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)}><IconPlus size={20} aria-hidden="true" /></button>
    <div id={id} className={`${styles.options} ${open ? styles.open : ""}`} onClick={() => setOpen(false)}>{children}</div>
  </div>;
}
