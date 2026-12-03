import { Suspense } from "react";
import Loading from "./loading";
import { DiscussionScreen } from "@/features/comments/components/discussion-screen";
import type { DiscussionPageProps } from "@/features/comments/interfaces/comments";
export const metadata = { title: "Review discussion | RateFreak" };
async function Content({ params }: DiscussionPageProps) { const { id } = await params; return <DiscussionScreen reviewId={id.toLowerCase()} />; }
export default function DiscussionPage(props: DiscussionPageProps) { return <Suspense fallback={<Loading />}><Content {...props} /></Suspense>; }
