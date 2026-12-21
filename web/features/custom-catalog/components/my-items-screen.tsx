"use client";
import { IconArrowLeft } from "@tabler/icons-react";
import { PageActions } from "@/components/ui/page-actions";
import { Pagination } from "@/components/ui/pagination";
import Link from "next/link";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiRequest } from "@/shared/api/request";
import type { CatalogPage } from "@/features/catalog/interfaces/catalog-page";
import { CollectionSession } from "@/features/collections/components/collection-session";
import { LoadingState } from "@/components/ui/loading-state";
import { ErrorState } from "@/components/ui/error-state";
import type { OwnItemsProps } from "../interfaces/custom-catalog";
import pageStyles from "./my-items-screen.module.css";
import styles from "./custom-catalog.module.css";
export function MyItemsScreen() { return <div className={styles.screen}><Link data-back-link="true" aria-label="Back to catalog" className={`${styles.link} ${styles.back}`} href="/catalog"><IconArrowLeft size={18} aria-hidden="true" /><span data-back-label="true">Back to catalog</span></Link><header className={styles.heading}><h1>Your corner of the catalog.</h1><p>Manage everything you’ve created, including private and archived items.</p><nav className={pageStyles.links} aria-label="Your item actions"><PageActions label="Your item actions"><Link className={styles.link} href="/catalog/new">Create an item</Link><Link className={styles.link} href="/catalog/categories">Manage categories</Link></PageActions></nav></header><CollectionSession subject="catalog items" requireAccount returnTo="/catalog/mine">{({ viewer, active }) => <OwnItems viewer={viewer} active={active} />}</CollectionSession></div>; }
function OwnItems({ viewer, active }: OwnItemsProps) {
  const [page, setPage] = useState(1); const query = useQuery({ queryKey: ["custom-items", viewer, "list", page], queryFn: ({ signal }) => apiRequest<CatalogPage>(`media?ownOnly=true&page=${page}`, { signal }), enabled: active, retry: false });
  if (query.isPending) return <LoadingState label="Loading your items…" />;
  if (query.isError) return <ErrorState title="Your items are unavailable." onRetry={() => void query.refetch()} />;
  return <><ul className={styles.list}>{query.data.items.map(item => <li key={item.id}><span>{item.title}</span><Link href={`/catalog/${item.id}/edit`}>Manage {item.title}</Link></li>)}</ul>{!query.data.items.length && <p>You haven’t created any items yet.</p>}<Pagination page={page} totalPages={query.data.totalPages} label="Your item pages" onPageChange={setPage} /></>;
}
