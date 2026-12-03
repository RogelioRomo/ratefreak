"use client";
import { safeBrowseReturnTo } from "@/shared/navigation/browse-return";
import { Avatar } from "@/features/profiles/components/avatar";
import Link from "next/link";
import { ReportControl } from "@/features/reporting/components/report-control";
import { ApiError } from "@/shared/api/api-error";
import { useState } from "react";
import { useSearchParams } from "next/navigation";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/error-state";
import { RefreshStatus } from "@/components/ui/refresh-status";
import { LoadingState } from "@/components/ui/loading-state";
import type { MediaActivityProps, ReviewEntryProps } from "../interfaces/component-props";
import { reviewPage } from "../query/filters";
import { useReviews } from "../hooks/use-personal";
import styles from "./personal.module.css";
function ReviewEntry({ review, available = true }: ReviewEntryProps & {available?:boolean}) {
  const [revealed, setRevealed] = useState(false);
  return <article className={styles.review}><header><h3><Avatar reference={review.author.avatarUrl} /><Link href={`/users/${review.author.handle}`}>{review.author.displayName}</Link></h3><p>@{review.author.handle} · <time dateTime={review.createdAt}>{review.createdAt.slice(0, 10)}</time></p></header>
    {review.isSpoiler && <Button variant="secondary" aria-expanded={revealed} onClick={() => setRevealed(!revealed)}>{revealed ? "Hide spoilers" : "Show spoilers"}</Button>}
    {(!review.isSpoiler || revealed) && <p className={styles.body}>{review.body}</p>}
    <ReportControl target={{type:"review",id:review.id,authorId:review.author.id}} available={available}/>
    <Link className={styles.link} href={`/reviews/${review.id}`}>Comments</Link>
  </article>;
}
export function PublicReviews({ mediaId }: MediaActivityProps) {
  const search = useSearchParams(); const page = reviewPage(new URLSearchParams(search.toString()));
  const reviews = useReviews(mediaId, page);
  const source = search.getAll("returnTo").length === 1 ? safeBrowseReturnTo(search.get("returnTo")) : null;
  const href = (next: number) => {
    const query = new URLSearchParams();
    if (source) query.set("returnTo", source);
    if (next > 1) query.set("reviewsPage", String(next));
    return `/catalog/${mediaId}${query.size ? `?${query}` : ""}`;
  };
  return <section className={styles.section} aria-labelledby="community-reviews"><h2 id="community-reviews">Community reviews</h2>
    <RefreshStatus active={!!reviews.data && reviews.isFetching} label="Refreshing reviews…" />{page === null ? <><div role="alert">Invalid review page.</div><Link className={styles.link} href={href(1)}>Reset review page</Link></> : reviews.isPending ? <LoadingState layout="list" label="Loading reviews…" /> : reviews.isError && !reviews.data ? <ErrorState title="Reviews unavailable." description="Please wait if requests are limited, then try again." onRetry={() => void reviews.refetch()} /> : <>
      {reviews.isError && <ErrorState title="Reviews unavailable." description="We couldn’t refresh reviews. Your report draft is kept." onRetry={() => void reviews.refetch()}/>}
      <div hidden={reviews.error instanceof ApiError && reviews.error.status === 404} inert={reviews.error instanceof ApiError && reviews.error.status === 404}>
      <p className={styles.hint}>{reviews.data.totalCount} {reviews.data.totalCount === 1 ? "review" : "reviews"}</p>
      {!reviews.data.items.length ? <div className={styles.empty}><p>{page > 1 ? "No reviews on this page." : "No reviews yet. Yours could be the first."}</p>{page > 1 && <Link className={styles.link} href={href(1)}>First review page</Link>}</div> : <ul className={styles.reviewList} aria-busy={reviews.isFetching}>{reviews.data.items.map(review => <li key={review.id}><ReviewEntry review={review} available={!(reviews.error instanceof ApiError && reviews.error.status === 404)} /></li>)}</ul>}
      <nav className={styles.pagination} aria-label="Review pages">{page > 1 ? <Link href={href(page - 1)}>Previous reviews</Link> : <span>Previous reviews</span>}<span>Page {page}</span>{page < Math.ceil(reviews.data.totalCount / 20) && page < 10000 ? <Link href={href(page + 1)}>Next reviews</Link> : <span>Next reviews</span>}</nav>
      </div>
    </>}
  </section>;
}
