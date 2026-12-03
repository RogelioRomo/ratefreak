"use client";
import Link from "next/link";
import { ApiError } from "@/shared/api/api-error";
import type { ErrorStateProps } from "./interfaces/error-state-props";
import { ErrorState } from "./error-state";
import styles from "./feedback.module.css";

/** Feedback for reads only. Retrying must never resubmit an uncertain write. */
export function ReadErrorState({ error, title, description, onRetry, returnTo }: ErrorStateProps & { error: unknown; returnTo?: string }) {
  const status = error instanceof ApiError ? error.status : 0;
  const sessionExpired = status === 401;
  const inaccessible = status === 403 || status === 404;
  const limited = status === 429;
  return <>
    <ErrorState title={sessionExpired ? "Your session expired." : inaccessible ? "Content unavailable." : limited ? "Too many requests." : title}
      description={sessionExpired ? "Log in again to continue." : inaccessible ? "This content is missing or isn’t accessible to you." : limited ? "Please wait a moment before trying again." : error instanceof TypeError ? "Check your connection, then try again." : description ?? "We couldn’t load this content. Please try again."}
      onRetry={sessionExpired || inaccessible ? undefined : onRetry} />
    {sessionExpired && <div className={styles.recovery}><Link href={returnTo ? `/login?${new URLSearchParams({ returnTo })}` : "/login"}>Log in to continue</Link></div>}
  </>;
}
