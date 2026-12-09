import { IconStarFilled } from '@tabler/icons-react';
import styles from './rating-stars.module.css';

export function RatingStars({ value, label, showMaximum = true }: { value: number; label: string; showMaximum?: boolean }) {
  return <span className={styles.rating} role="img" aria-label={`${label}: ${value.toFixed(1)} / 5`}>
    <span className={styles.stars} aria-hidden="true">{Array.from({ length: 5 }, (_, index) => <span className={styles.star} key={index}>
      <IconStarFilled size={16} />
      <span className={styles.fill} style={{ width: `${Math.max(0, Math.min(1, value - index)) * 100}%` }}><IconStarFilled size={16} /></span>
    </span>)}</span>
    <span aria-hidden="true">{value.toFixed(1)}{showMaximum && " / 5"}</span>
  </span>;
}
