"use client";
import Link from "next/link";
import { ErrorState } from "@/components/ui/error-state";
import styles from "@/components/ui/feedback.module.css";
export default function PageError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return <div className={styles.pageError}>
    <ErrorState title="This page couldn’t load." description="Try loading the page again. If a save was interrupted, check whether it completed before submitting it again." onRetry={reset} />
    <Link href="/">Go home</Link>
  </div>;
}
