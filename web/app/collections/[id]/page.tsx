import { Suspense } from "react";
import Loading from "./loading";
import { CollectionDetailScreen } from "@/features/collections/components/collection-detail-screen";
import type { CollectionPageProps } from "@/features/collections/interfaces/component-props";
export const metadata = {title: "Collection | RateFreak"};
async function Content({params}: CollectionPageProps) {const {id} = await params; return <CollectionDetailScreen id={id}/>;}
export default function CollectionPage(props: CollectionPageProps) {return <Suspense fallback={<Loading />}><Content {...props}/></Suspense>;}
