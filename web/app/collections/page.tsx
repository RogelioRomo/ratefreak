import { Suspense } from "react";
import { CollectionsScreen } from "@/features/collections/components/collections-screen";
import Loading from "./loading";
export const metadata = {title: "Collections | RateFreak"};
export default function CollectionsPage() { return <Suspense fallback={<Loading />}><CollectionsScreen/></Suspense>; }
