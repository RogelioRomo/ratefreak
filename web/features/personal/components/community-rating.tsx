import { RatingStars } from "@/components/ui/rating-stars";
import type { CommunityRatingProps } from "../interfaces/community-rating-props";
import styles from "./community-rating.module.css";

export function CommunityRating({ aggregate }: CommunityRatingProps) {
  if (aggregate.count === 0 || aggregate.average === null) return <p>No ratings yet.</p>;
  return <div className={styles.score}>
    <RatingStars value={aggregate.average} label="Community rating" />
    <span className={styles.count}>{aggregate.count} {aggregate.count === 1 ? "rating" : "ratings"}</span>
  </div>;
}
