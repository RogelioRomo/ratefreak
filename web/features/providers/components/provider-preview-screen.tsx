"use client";
import { DiscogsAttribution } from "@/features/providers/components/discogs-attribution";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { safePreviewReturnTo } from "@/features/auth/query/return-to";
import { BrowseReturnLink } from "@/shared/navigation/browse-navigation";
import { IconArrowLeft } from "@tabler/icons-react";
import { LoadingState } from "@/components/ui/loading-state";
import { ErrorState } from "@/components/ui/error-state";
import { MediaArtwork } from "@/features/catalog/components/media-artwork";
import { MusicMetadata } from "@/features/catalog/components/music-metadata";
import { BookMetadata } from "@/features/catalog/components/book-metadata";
import { mediaLabels } from "@/features/catalog/query/filters";
import type { ProviderPreviewProps } from "../interfaces/component-props";
import { providerIdentity, providerNames } from "../query/identity";
import { useProviders, useExternalMedia } from "../hooks/use-providers";
import { ProviderAttribution } from "./provider-attribution";
import { ProviderError } from "./provider-error";
import { ProviderAccess } from "./provider-access";
import { previewHref } from "../query/identity";
import { ImportControl } from "./import-control";
import styles from "./providers.module.css";
export function ProviderPreviewScreen(props: ProviderPreviewProps) {
  const search = useSearchParams();
  const identity = providerIdentity(props.provider, props.type, props.externalId);
  const base = identity ? previewHref(identity) : "/catalog/discover";
  const continuation = safePreviewReturnTo(`${base}${search.size ? `?${search}` : ""}`) ?? base;
  return <ProviderAccess returnTo={continuation}><ProviderPreviewContent {...props} /></ProviderAccess>;
}

function ProviderPreviewContent({ provider, type, externalId }: ProviderPreviewProps) {
  const identity = providerIdentity(provider, type, externalId);
  const capabilities = useProviders();
  const cap = capabilities.data?.find(x => x.name === identity?.provider);
  const media = useExternalMedia(identity, !!cap?.enabled && !!identity && cap.supportedTypes.includes(identity.type));
  return <div className={styles.screen}>
    <BrowseReturnLink className={styles.back} fallback="/catalog/discover"><IconArrowLeft size={18} aria-hidden="true" /></BrowseReturnLink>
    {identity && (capabilities.isPending || capabilities.isError || (cap?.enabled && (media.isPending || media.isError))) && <h1 className={styles.stateTitle}>Provider preview.</h1>}
    {!identity ? <><h1 className={styles.stateTitle}>Preview unavailable.</h1><ErrorState title="Invalid provider title." description="Return to discovery to find a valid title." /></> : capabilities.isPending ? <LoadingState layout="detail" label="Loading provider…" /> : capabilities.isError ? <ProviderError error={capabilities.error} onRetry={() => void capabilities.refetch()} /> : !cap?.enabled || !cap.supportedTypes.includes(identity.type) ? <><h1 className={styles.stateTitle}>Provider unavailable.</h1><p>This provider is not currently enabled. Browse the local catalog or try another provider.</p><Link className={styles.link} href="/catalog">Browse the catalog</Link></> : <>
      {media.isPending ? <LoadingState layout="detail" label="Loading preview…" /> : media.isError ? <ProviderError error={media.error} onRetry={() => void media.refetch()} /> : <article className={styles.detail}>
        <div className={styles.artwork}><MediaArtwork reference={media.data.imageReference} title={media.data.title} type={media.data.type} sizes="(max-width: 368px) calc(100vw - 3rem), 320px" /></div>
        <div className={styles.content}><h1>{media.data.title}</h1><p className={styles.meta}>{mediaLabels[media.data.type]} · {providerNames[identity.provider]} preview</p>{media.data.type === "book" ? <BookMetadata metadata={media.data.metadata} externalId={identity.externalId} /> : media.data.type === "song" || media.data.type === "album" ? <MusicMetadata metadata={media.data.metadata} /> : <p className={styles.meta}>{media.data.releaseDate ? <time dateTime={media.data.releaseDate}>{media.data.releaseDate}</time> : "Release date unavailable"}</p>}
          <DiscogsAttribution id={identity.provider === "discogs" ? identity.externalId : null} />
          <ImportControl identity={identity} />
          <section className={styles.description} aria-labelledby="preview-about"><h2>About this title</h2><p>{media.data.description?.trim() || "No description available yet."}</p></section>
        </div>
      </article>}
      <ProviderAttribution capability={cap} />
    </>}
  </div>;
}
