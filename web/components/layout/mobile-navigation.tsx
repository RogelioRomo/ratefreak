"use client";

import { useEffect, useId, useRef, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { IconHome, IconSearch, IconBooks, IconFolders, IconDots, IconX } from "@tabler/icons-react";
import type { MobileNavigationProps } from "./interfaces/mobile-navigation-props";
import { InstallControl } from "@/features/pwa/components/install-control";
import { ThemeControl } from "./theme-control";
import { useSession } from "@/features/auth/hooks/use-session";
import { useNotificationCount } from "@/features/notifications/hooks/use-notifications";
import styles from "./mobile-navigation.module.css";

export function MobileNavigation({ children }: MobileNavigationProps) {
  const pathname = usePathname();
  const session = useSession();
  const count = useNotificationCount();
  const unread = session.account && !session.isTransitioning && !session.isLoading && !session.error && !count.isError ? count.data?.unreadCount ?? 0 : 0;
  const destinations = [
    { href: "/", label: "Home", icon: IconHome },
    { href: "/catalog", label: "Catalog", icon: IconSearch },
    { href: "/library", label: "Library", icon: IconBooks },
    { href: "/collections", label: "Collections", icon: IconFolders },
  ];
  const active = (href: string) => pathname === href || href !== "/" && pathname.startsWith(`${href}/`);
  const dialog = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const previousOverflow = useRef<string | null>(null);
  const [open, setOpen] = useState(false);
  const id = useId();

  function restore() {
    if (previousOverflow.current !== null) {
      document.body.style.overflow = previousOverflow.current;
      previousOverflow.current = null;
    }
    setOpen(false);
    trigger.current?.focus();
  }

  function close() {
    dialog.current?.close();
  }

  useEffect(() => {
    const desktop = window.matchMedia("(min-width: 36.001rem)");
    const handleResize = () => { if (desktop.matches && dialog.current?.open) dialog.current.close(); };
    desktop.addEventListener("change", handleResize);
    return () => {
      desktop.removeEventListener("change", handleResize);
      if (previousOverflow.current !== null) document.body.style.overflow = previousOverflow.current;
    };
  }, []);

  return <div className={styles.mobile}>
    <nav className={styles.quick} aria-label="Quick navigation">
      {destinations.map(({ href, label, icon: Icon }) => <Link key={href} href={href} aria-current={active(href) ? "page" : undefined}><Icon size={22} stroke={1.75} aria-hidden="true" /><span>{label}</span></Link>)}
    <button ref={trigger} className={styles.more} type="button" aria-label={unread > 0 ? `More navigation options, ${unread} unread ${unread === 1 ? "notification" : "notifications"}` : "More navigation options"} aria-expanded={open} aria-controls={id} aria-haspopup="dialog" onClick={() => {
      dialog.current?.showModal();
      previousOverflow.current = document.body.style.overflow;
      document.body.style.overflow = "hidden";
      setOpen(true);
    }}><span className={styles.moreIcon}><IconDots size={22} stroke={1.75} aria-hidden="true" />{unread > 0 && <span className={styles.badge} aria-hidden="true">{unread > 99 ? "99+" : unread}</span>}</span><span>More</span></button>
    </nav>
    <dialog ref={dialog} id={id} className={styles.panel} aria-label="Navigation menu" onClose={restore} onCancel={(event) => { event.preventDefault(); close(); }}>
      <div className={styles.heading}>
        <span className={styles.brand}>RateFreak<span>.</span></span>
        <button className={styles.iconButton} type="button" aria-label="Close menu" onClick={close} autoFocus><IconX size={24} stroke={1.75} aria-hidden="true" /></button>
      </div>
      <nav aria-label="Mobile navigation" onClick={(event) => {
        if ((event.target as HTMLElement).closest("a")) close();
      }}>{children}</nav>
      <div className={styles.utilities}>
        <InstallControl />
        <div className={styles.theme}><span>Theme</span><ThemeControl /></div>
        <Link className={styles.credits} href="/credits" onClick={close}>Credits</Link>
      </div>
    </dialog>
  </div>;
}
