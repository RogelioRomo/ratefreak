import { Suspense } from "react";
import { CatalogScreen } from "@/features/catalog/components/catalog-screen";
import Loading from "./loading";
export const metadata = { title: "Catalog | RateFreak" };
export default function CatalogPage() {
  return <Suspense fallback={<Loading />}><CatalogScreen /></Suspense>;
}
