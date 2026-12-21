"use client";
import { useAggregate } from "../hooks/use-personal";
import { CommunityRating } from "./community-rating";
import styles from "./community-rating.module.css";

export function CommunityRatingSummary({ mediaId }: { mediaId: string }) {
  const aggregate = useAggregate(mediaId);
  return <section className={styles.summary} aria-label="Community rating">
    <h2>Community rating</h2>
    {aggregate.isPending ? <p role="status">Loading community rating…</p>
      : aggregate.isError ? <div><p role="alert">Community rating unavailable.</p><button type="button" className={styles.retry} onClick={() => void aggregate.refetch()}>Retry</button></div>
      : <CommunityRating aggregate={aggregate.data} />}
  </section>;
}
