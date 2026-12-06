"use client";

import { useDemo } from "@/features/demo/demo-context";
import Link from "next/link";
import { NotificationLink } from "@/features/notifications/components/notification-link";
import { usePathname } from "next/navigation";
import { useSession } from "../hooks/use-session";
import { LogoutControl } from "./logout-control";
import styles from "./auth-navigation.module.css";

export function AuthNavigation() {
  const demo = useDemo();
  const session = useSession();
  const pathname = usePathname();
  return <div className={styles.links}>
    <Link href="/" aria-current={pathname === "/" ? "page" : undefined}>Home</Link>
    <Link href="/catalog" aria-current={pathname === "/catalog" || pathname.startsWith("/catalog/") ? "page" : undefined}>Catalog</Link>
    <Link href="/collections" aria-current={pathname === "/collections" || pathname.startsWith("/collections/") ? "page" : undefined}>Collections</Link>
    {!demo && (session.account ? <><Link href="/library" aria-current={pathname === "/library" || pathname.startsWith("/library/") ? "page" : undefined}>Library</Link><Link href="/account" aria-current={pathname === "/account" ? "page" : undefined}>Account</Link><NotificationLink /></>
      : session.account === null ? <><Link href="/login" aria-current={pathname === "/login" ? "page" : undefined}>Log in</Link><Link href="/register" className={styles.register}>Create account</Link></>
      : <span className={styles.status}>{session.error ? <Link href="/account">Account unavailable</Link> : "Checking session…"}</span>)}
    {!demo && <LogoutControl />}
  </div>;
}
