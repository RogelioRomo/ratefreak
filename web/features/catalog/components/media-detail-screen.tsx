"use client";
import { DiscogsAttribution } from "@/features/providers/components/discogs-attribution";
import { PageActions } from "@/components/ui/page-actions";
import { BrowseReturnLink } from "@/shared/navigation/browse-navigation";
import { CatalogReportControls } from "@/features/custom-catalog/components/catalog-report-controls";
import { useCatalogViewer } from "@/features/custom-catalog/hooks/use-catalog-viewer";
import { CommunityRatingSummary } from "@/features/personal/components/community-rating-summary";
import { TitleActivity } from "@/features/personal/components/title-activity";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { safePreviewReturnTo } from "@/features/auth/query/return-to";
import { IconArrowLeft } from "@tabler/icons-react";
import { ApiError } from "@/shared/api/api-error";
import { ReadErrorState } from "@/components/ui/read-error-state";
import { ErrorState } from "@/components/ui/error-state";
import { RefreshStatus } from "@/components/ui/refresh-status";
import { MissingState } from "@/components/ui/missing-state";
import { isRecoverableReadError } from "@/shared/api/is-recoverable-read-error";
import { LoadingState } from "@/components/ui/loading-state";
import type { MediaDetailScreenProps } from "../interfaces/component-props";
import { useMedia } from "../hooks/use-media";
import { isMediaId, mediaLabels } from "../query/filters";
import { CatalogCredits } from "@/features/credits/components/catalog-credits";
import { MediaArtwork } from "./media-artwork";
import { MusicMetadata } from "./music-metadata";
import { BookMetadata } from "./book-metadata";
import styles from "./media-detail-screen.module.css";

export function MediaDetailScreen({ id }: MediaDetailScreenProps) {
  const search = useSearchParams();
  const loginReturnTo = safePreviewReturnTo(`/catalog/${id}${search.size ? `?${search}` : ""}`) ?? `/catalog/${id}`;
  const media = useMedia(id);
  const { viewer } = useCatalogViewer();
  const missing = !isMediaId(id) || (media.error instanceof ApiError && media.error.status === 404);
  return <div className={styles.screen}>
    <BrowseReturnLink className={styles.back} fallback="/catalog"><IconArrowLeft size={18} aria-hidden="true" /></BrowseReturnLink>
    {missing ? <MissingState title="Title not found." description="This title may have been removed, or the link is incorrect. Browse the catalog to find another." href="/catalog" linkLabel="Browse the catalog" />
      : media.isPending ? <LoadingState layout="detail" label="Loading title…" />
      : !media.data || (media.isError && !isRecoverableReadError(media.error)) ? <ReadErrorState error={media.error} returnTo={`/catalog/${id}`} title="Title unavailable." onRetry={() => void media.refetch()} />
      : <><RefreshStatus active={media.isFetching} label="Refreshing title…" />{media.isError && <ErrorState title="Title unavailable." description="We couldn’t refresh this title. Showing the previous version; your draft is kept." onRetry={() => void media.refetch()} />}<article className={styles.detail} aria-busy={media.isFetching}>
        <div className={styles.artwork}><MediaArtwork reference={media.data.imageReference} title={media.data.title} type={media.data.type} sizes="(max-width: 32rem) 25vw, (max-width: 40rem) 128px, 320px" /></div>
        <div className={styles.content}>
          <div className={styles.intro}>
          <p className={styles.type}>{media.data.category?.name ?? mediaLabels[media.data.type]}</p>
          <h1>{media.data.title}</h1><DiscogsAttribution id={media.data.discogsSource?.id} />
          {(media.data.canManage || media.data.creatorUserId === viewer) && <PageActions label="Title actions"><Link className={styles.manageLink} href={`/catalog/${id}/edit`}>Manage item</Link></PageActions>}
          {media.data.type === "book" ? <BookMetadata metadata={media.data.metadata} externalId={media.data.externalIds?.find(identity => identity.provider === "openlibrary" && identity.namespace === "work")?.externalId} />
            : media.data.type === "song" || media.data.type === "album" ? <MusicMetadata metadata={media.data.metadata} />
            : media.data.type !== "custom" && <p className={styles.date}>{media.data.releaseDate ? <time dateTime={media.data.releaseDate}>{new Date(`${media.data.releaseDate}T00:00:00Z`).toLocaleDateString("en", { year: "numeric", month: "long", day: "numeric", timeZone: "UTC" })}</time> : "Release date unavailable"}</p>}
          <CommunityRatingSummary mediaId={id.toLowerCase()} />
          </div>
          <section className={styles.description} aria-labelledby="about-title"><h2>About this title</h2><p>{media.data.description?.trim() || "No description available yet."}</p></section>
          <div className={styles.credits}><CatalogCredits type={media.data.type} providers={media.data.externalIds?.map(identity => identity.provider) ?? []} /></div>
        </div>
      </article><CatalogReportControls item={media.data} /><TitleActivity loginReturnTo={loginReturnTo} mediaId={id.toLowerCase()} canShareRating={media.data.visibility === "public" && media.data.category?.scope === "public" && media.data.category.isHidden === false && media.data.isHidden === false && media.data.isArchived === false} /></>}
  </div>;
}
