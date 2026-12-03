import { Suspense } from "react";
import { HistoryScreen } from "@/features/personal/components/history-screen";
import Loading from "./loading";
export const metadata = { title: "Your history | RateFreak" };
export default function HistoryPage() { return <Suspense fallback={<Loading />}><HistoryScreen /></Suspense>; }
