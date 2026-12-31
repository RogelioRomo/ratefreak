'use client';
import { DiscogsAttribution } from "@/features/providers/components/discogs-attribution";
import Link from 'next/link';
import { MediaArtwork } from '@/features/catalog/components/media-artwork';
import { useAggregate } from '@/features/personal/hooks/use-personal';
import { RatingStars } from '@/components/ui/rating-stars';
import type { CollectionItem } from '../interfaces/contents';
import styles from './collections.module.css';

export function CollectionItemSummary({ item }: { item: CollectionItem }) {
  const rating = useAggregate(item.mediaItemId);
  return <div className={styles.itemSummary}>
    <span className={styles.position} aria-label={`Position ${item.position}`}>{item.position}</span>
    <Link href={`/catalog/${item.mediaItemId}`} className={styles.artwork} tabIndex={-1} aria-hidden="true"><MediaArtwork reference={item.media.imageReference} title={item.media.title} type={item.media.type} sizes="64px" /></Link>
    <div className={styles.itemDetails}><Link className={styles.title} href={`/catalog/${item.mediaItemId}`}>{item.media.title}</Link>
      <DiscogsAttribution id={item.media.discogsSource?.id} /><div className={styles.hint}>{rating.isError ? 'Community rating unavailable.' : !rating.data ? 'Loading community rating…' : rating.data.count === 0 || rating.data.average === null ? 'No community ratings yet.' : <RatingStars value={rating.data.average} label="Community rating" />}</div>
    </div>
  </div>;
}
