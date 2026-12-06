"use client";
import { useDemo } from "@/features/demo/demo-context";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ReadErrorState } from "@/components/ui/read-error-state";
import { ErrorState } from "@/components/ui/error-state";
import { RefreshStatus } from "@/components/ui/refresh-status";
import { LoadingState } from "@/components/ui/loading-state";
import { useCatalog } from "../hooks/use-catalog";
import { parseFilters } from "../query/filters";
import { CatalogFilters } from "./catalog-filters";
import { CatalogResults } from "./catalog-results";
import styles from "./catalog-screen.module.css";

export function CatalogScreen() {
  const demo = useDemo();
  const search = useSearchParams();
  const filters = parseFilters(new URLSearchParams(search.toString()));
  const catalog = useCatalog(filters);
  return <div className={styles.screen}>
    <header className={styles.heading}><h1>The catalog.</h1><p>{demo ? <>Original fictional titles.<br />Explore the sample catalog.</> : <>Provider titles and things people create.<br />Find something worth rating.</>}</p></header>
    {!demo && <nav className={styles.actions} aria-label="Catalog actions">
      <Link className={styles.recovery} href="/catalog/discover">Find titles from providers</Link>
      <Link className={styles.recovery} href="/catalog/new">Create an item</Link>
      <Link className={styles.recovery} href="/catalog/mine">My items</Link>
    </nav>}
    {!filters ? <><ErrorState title="Invalid catalog filters." description="This link contains unsupported or repeated filters. Reset them to browse the catalog." /><Link className={styles.recovery} href="/catalog">Reset filters</Link></> : <>
      <RefreshStatus active={!!catalog.data && catalog.isFetching} label="Refreshing catalog…" /><CatalogFilters key={search.toString()} filters={filters} />
      <div aria-busy={!catalog.isPending && catalog.isFetching}>{catalog.isPending ? <LoadingState layout="catalog" label="Loading catalog…" /> : catalog.isError ? <ReadErrorState error={catalog.error} title="Catalog unavailable." onRetry={() => void catalog.refetch()} /> : <CatalogResults data={catalog.data} filters={filters} />}</div>
    </>}
  </div>;
}
