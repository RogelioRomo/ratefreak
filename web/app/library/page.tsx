import { Suspense } from "react";
import { LibraryScreen } from "@/features/personal/components/library-screen";
import Loading from "./loading";
export const metadata = { title: "Your library | RateFreak" };
export default function LibraryPage() {
  return <Suspense fallback={<Loading />}><LibraryScreen /></Suspense>;
}
