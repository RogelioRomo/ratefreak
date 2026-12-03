import { Suspense } from "react";
import { DiscoveryScreen } from "@/features/providers/components/discovery-screen";
import Loading from "./loading";
export const metadata = { title: "Find titles | RateFreak" };
export default function DiscoveryPage() {
  return <Suspense fallback={<Loading />}><DiscoveryScreen /></Suspense>;
}
