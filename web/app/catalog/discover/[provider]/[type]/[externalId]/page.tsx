import { Suspense } from "react";
import { ProviderPreviewScreen } from "@/features/providers/components/provider-preview-screen";
import Loading from "./loading";
import type { ProviderPreviewPageProps } from "@/features/providers/interfaces/component-props";
export const metadata = { title: "Provider preview | RateFreak" };
async function PreviewContent({ params }: ProviderPreviewPageProps) {
  return <ProviderPreviewScreen {...await params} />;
}
export default function PreviewPage(props: ProviderPreviewPageProps) {
  return <Suspense fallback={<Loading />}><PreviewContent {...props} /></Suspense>;
}
