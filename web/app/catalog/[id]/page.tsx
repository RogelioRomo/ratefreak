import { Suspense } from "react";
import { MediaDetailScreen } from "@/features/catalog/components/media-detail-screen";
import Loading from "./loading";
import type { MediaPageProps } from "@/features/catalog/interfaces/component-props";
export const metadata = { title: "Media details | RateFreak" };
async function MediaContent({ params }: MediaPageProps) {
  const { id } = await params;
  return <MediaDetailScreen id={id} />;
}
export default function MediaPage(props: MediaPageProps) {
  return <Suspense fallback={<Loading />}><MediaContent {...props} /></Suspense>;
}
