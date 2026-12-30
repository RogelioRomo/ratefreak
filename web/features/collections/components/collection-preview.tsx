"use client";
import { DiscogsAttribution } from "@/features/providers/components/discogs-attribution";
import { useQuery } from "@tanstack/react-query";
import { MediaArtwork } from "@/features/catalog/components/media-artwork";
import { getItems } from "../api/contents";
import styles from "./collections.module.css";

export function CollectionPreview({ id, viewer, revision, active }: { id: string; viewer: string; revision: number; active: boolean }) {
  const preview = useQuery({
    queryKey: ["collections", viewer, "items", id.toLowerCase(), revision, 1],
    queryFn: ({ signal }) => getItems(id, 1, signal),
    enabled: active,
    staleTime: 30_000,
    retry: false,
  });
  const items = active ? preview.data?.items.slice(0, 5) : undefined;
  if (!items?.length) return null;
  return <div className={styles.preview} aria-label="First five titles">{items.map(item => <div className={styles.previewCover} key={item.id}><MediaArtwork reference={item.media.imageReference} title={item.media.title} type={item.media.type} sizes="64px" /><DiscogsAttribution id={item.media.discogsSource?.id} /></div>)}</div>;
}
