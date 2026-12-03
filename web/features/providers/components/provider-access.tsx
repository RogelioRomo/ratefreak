"use client";
import { Fragment, type ReactNode } from "react";
import Link from "next/link";
import { useSession } from "@/features/auth/hooks/use-session";
import { ErrorState } from "@/components/ui/error-state";
import { LoadingState } from "@/components/ui/loading-state";
import styles from "./providers.module.css";

export function ProviderAccess({ returnTo, children }: { returnTo: string; children: ReactNode }) {
  const session = useSession();
  if (session.error) return <ErrorState title="Session unavailable." description="We couldn’t check your session. Please try again." onRetry={() => void session.refresh()} />;
  if (session.isLoading || session.isTransitioning || session.account === undefined) return <LoadingState label="Checking your session…" />;
  if (!session.account) return <section className={styles.guidance}>
    <h1 className={styles.stateTitle}>Discover more with an account.</h1>
    <p>Log in to search providers and preview titles. You can still browse the public catalog.</p>
    <p><Link className={styles.link} href={`/login?${new URLSearchParams({ returnTo })}`}>Log in to discover titles</Link></p>
    <Link className={styles.link} href="/catalog">Browse the catalog</Link>
  </section>;
  return <Fragment key={session.account.id}>{children}</Fragment>;
}
