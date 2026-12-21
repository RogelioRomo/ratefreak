"use client";
import { IconArrowLeft } from "@tabler/icons-react";
import Link from "next/link";
import { useEffect } from "react";
import type { ComponentProps } from "react";
import { useSearchParams } from "next/navigation";
import { browseDetailHref, safeBrowseReturnTo } from "./browse-return";

// Ephemeral, bounded, per-tab positions. No account data or draft is persisted.
const positions = new Map<string, { y: number; target: string }>();

export function BrowseLink({ source, href, onClick, ...props }: Omit<ComponentProps<typeof Link>, "href"> & { href: string; source: string }) {
  const target = browseDetailHref(href, source);
  return <Link {...props} href={target} onClick={event => {
    onClick?.(event);
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || props.target === "_blank" || !safeBrowseReturnTo(source)) return;
    positions.delete(source);
    positions.set(source, { y: window.scrollY, target });
    if (positions.size > 30) positions.delete(positions.keys().next().value!);
  }} />;
}

export function useBrowseRestoration(source: string, ready: boolean) {
  useEffect(() => {
    if (!ready) return;
    const position = positions.get(source);
    if (!position) return;
    const frame = requestAnimationFrame(() => {
      positions.delete(source);
      window.scrollTo(0, position.y);
      if (document.activeElement === document.body) {
        Array.from(document.links).find(link => link.getAttribute("href") === position.target)?.focus({ preventScroll: true });
      }
    });
    return () => cancelAnimationFrame(frame);
  }, [source, ready]);
}

export function BrowseReturnLink({ fallback, className, children }: { fallback: "/catalog" | "/catalog/discover"; className?: string; children?: React.ReactNode }) {
  const search = useSearchParams();
  const source = search.getAll("returnTo").length === 1 ? safeBrowseReturnTo(search.get("returnTo")) : null;
  const href = source ?? fallback;
  const label = href.startsWith("/library") ? "Back to library" : href.startsWith("/catalog/discover") ? "Back to discovery" : "Back to catalog";
  return <Link data-back-link="true" aria-label={label} className={className} href={href} scroll={positions.has(href) ? false : undefined}>{children ?? <IconArrowLeft size={18} aria-hidden="true" />}<span data-back-label="true">{label}</span></Link>;
}
