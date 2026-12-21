"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useSession } from "@/features/auth/hooks/use-session";
import { ApiError } from "@/shared/api/api-error";
import { Button } from "@/components/ui/button";
import { LoadingState } from "@/components/ui/loading-state";
import type { MediaActivityProps, RetainedActivityProps } from "../interfaces/component-props";
import { useTracking, useRating, useOwnReview } from "../hooks/use-personal";
import { TrackingForm } from "./tracking-form";
import { RatingForm } from "./rating-form";
import { ReviewForm } from "./review-form";
import { PersonalReadError } from "./personal-error";
import styles from "./personal.module.css";
export function PersonalControls({ mediaId, canShareRating = false, loginReturnTo = `/catalog/${mediaId}` }: MediaActivityProps & { canShareRating?: boolean }) {
  const session = useSession();
  const [rememberedAccount, setRememberedAccount] = useState<string | null>(session.account?.id ?? null);
  const accountId = session.account === undefined ? rememberedAccount : session.account?.id ?? null;
  // Keep drafts concealed during a check; a confirmed identity change replaces the keyed subtree.
  if (session.account !== undefined && accountId !== rememberedAccount) setRememberedAccount(accountId);
  const active = !!session.account && !session.error && !session.isTransitioning && !session.isLoading;
  return <>
    {session.error ? <section className={styles.section}><h2>Your activity</h2><p role="alert">Your session could not be checked.</p><Button variant="secondary" onClick={() => void session.refresh()}>Retry session</Button></section>
      : !active && session.account !== null ? <LoadingState label="Checking your session…" />
      : session.account === null ? <section className={styles.section}><h2>Make room for your take.</h2><p>Track this item, give it a score, or write a review.</p><Link className={styles.link} href={`/login?${new URLSearchParams({ returnTo: loginReturnTo })}`}>Log in to track, rate or review</Link></section> : null}
    {accountId && <div className={styles.privateLayout} hidden={!active} inert={!active}><fieldset className={styles.retained} disabled={!active}>
      <PrivateForms key={`${accountId}:${mediaId}`} accountId={accountId} mediaId={mediaId} active={active} loginReturnTo={loginReturnTo} canShareRating={canShareRating} />
    </fieldset></div>}
  </>;
}
function PrivateForms({ accountId, mediaId, active, canShareRating, loginReturnTo = `/catalog/${mediaId}` }: RetainedActivityProps & { canShareRating?: boolean }) {
  const tracking = useTracking(accountId, mediaId, active), rating = useRating(accountId, mediaId, active), review = useOwnReview(accountId, mediaId, active);
  const session = useSession();
  const [expired, setExpired] = useState(false);
  const unauthorized = [tracking.error, rating.error, review.error].some(error => error instanceof ApiError && error.status === 401);
  const { refresh } = session;
  useEffect(() => {
    let active = true;
    if (unauthorized) void refresh().catch(() => {}).then(() => { if (active) setExpired(true); });
    return () => { active = false; };
  }, [unauthorized, refresh]);
  if (unauthorized || expired) return <section className={styles.section}><h2>Your activity</h2><p role="alert">Your session expired.</p><Link className={styles.link} href={`/login?${new URLSearchParams({ returnTo: loginReturnTo })}`}>Log in to continue</Link></section>;
  return <div className={styles.personal}>
    <section className={`${styles.section} ${styles.ratingSection}`} aria-labelledby="rating-heading"><h2 id="rating-heading">Your rating</h2>
      {rating.isPending ? <LoadingState label="Loading your rating…" /> : rating.data === undefined ? <PersonalReadError error={rating.error!} retry={() => void rating.refetch()} /> : <><RatingForm accountId={accountId} mediaId={mediaId} saved={rating.data} canShareRating={canShareRating} />{rating.error && <PersonalReadError error={rating.error} retry={() => void rating.refetch()} />}</>}
    </section>
    <section className={styles.section} aria-labelledby="tracking-heading"><h2 id="tracking-heading">Your library</h2>
      {tracking.isPending ? <LoadingState label="Loading tracking…" /> : tracking.data === undefined ? <PersonalReadError error={tracking.error!} retry={() => void tracking.refetch()} /> : <><TrackingForm accountId={accountId} mediaId={mediaId} saved={tracking.data} />{tracking.error && <PersonalReadError error={tracking.error} retry={() => void tracking.refetch()} />}</>}
    </section>
    <section className={styles.section} aria-labelledby="review-heading"><h2 id="review-heading">Your review</h2>
      {review.isPending ? <LoadingState label="Loading your review…" /> : review.data === undefined ? <PersonalReadError error={review.error!} retry={() => void review.refetch()} /> : <><ReviewForm accountId={accountId} mediaId={mediaId} saved={review.data} />{review.error && <PersonalReadError error={review.error} retry={() => void review.refetch()} />}</>}
    </section>
  </div>;
}
