"use client";
import { Suspense } from "react";
import { LoadingState } from "@/components/ui/loading-state";
import type { MediaActivityProps } from "../interfaces/component-props";
import { PersonalControls } from "./personal-controls";
import { PublicReviews } from "./public-reviews";
import styles from "./personal.module.css";
export function TitleActivity({ mediaId, canShareRating = false, loginReturnTo }: MediaActivityProps & { canShareRating?: boolean }) {
  return <div id="title-activity" tabIndex={-1} className={styles.activity}><div className={styles.activityGrid}><PersonalControls loginReturnTo={loginReturnTo} mediaId={mediaId} canShareRating={canShareRating} /></div><Suspense fallback={<LoadingState layout="list" label="Loading reviews…" />}><PublicReviews mediaId={mediaId} /></Suspense></div>;
}
