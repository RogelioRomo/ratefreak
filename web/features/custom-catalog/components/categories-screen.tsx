"use client";
import { Pagination } from "@/components/ui/pagination";
import { IconArrowLeft } from "@tabler/icons-react";
import Link from "next/link";
import { resetFeeds } from "@/features/feeds/query/keys";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest } from "@/shared/api/request";
import { ApiError } from "@/shared/api/api-error";
import { CollectionSession } from "@/features/collections/components/collection-session";
import { useCollectionWrite } from "@/features/collections/hooks/use-collection-write";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { ReportControl } from "@/features/reporting/components/report-control";
import type { Category, CategoryPage, CategoryManagementProps, CategoryManagementEditorProps } from "../interfaces/custom-catalog";
import styles from "./custom-catalog.module.css";
export function CategoriesScreen() {
 return <div className={styles.screen}><header className={styles.heading}><h1>Categories.</h1><p>Find shared categories, rename your private categories, or manage the public catalog with administrator access.</p><Link className={styles.link} href="/catalog/new">Create an item and category</Link></header><CollectionSession subject="categories" requireAccount returnTo="/catalog/categories">{({ viewer, active }) => <Categories viewer={viewer} active={active} />}</CollectionSession></div>;
}
function Categories({ viewer, active }: CategoryManagementProps) {
 const client = useQueryClient(); const [search, setSearch] = useState(""); const [query, setQuery] = useState(""); const [admin, setAdmin] = useState(false); const [page, setPage] = useState(1); const [selected, setSelected] = useState<Category | null>(null);
 const categories = useQuery({ queryKey: ["categories", viewer, "management", admin, query, page], queryFn: ({ signal }) => admin ? apiRequest<CategoryPage>(`moderation/categories?${new URLSearchParams({ q: query, page: String(page), pageSize: "100" })}`, { signal }) : apiRequest<CategoryPage>(`categories?${new URLSearchParams({ q: query, page: String(page), pageSize: "100" })}`, { signal }), enabled: active, retry: false });
 const refresh = () => { setSelected(null); void resetFeeds(client); void client.invalidateQueries({ predicate: q => ["categories", "catalog", "custom-items", "collections"].includes(String(q.queryKey[0])) }); };
 return <div className={styles.form}><form className={styles.form} role="search" aria-label="Categories" onSubmit={e => { e.preventDefault(); setQuery(search.trim()); setPage(1); setSelected(null); }}><div className={styles.field}><label htmlFor="manage-category-search">Category search</label><input id="manage-category-search" type="search" maxLength={100} value={search} onChange={e => setSearch(e.target.value)} disabled={!active} /></div><div className={styles.actions}><Button disabled={!active}>Find categories</Button><Button type="button" variant="secondary" disabled={!active} onClick={() => { setAdmin(!admin); setSelected(null); setPage(1); }}>{admin && <IconArrowLeft size={18} aria-hidden="true" />}{admin ? "Back to accessible categories" : "Public category administration"}</Button></div></form>
 {categories.isPending ? <p role="status">Loading categories…</p> : categories.isError ? <p role="alert">{categories.error instanceof ApiError && categories.error.status === 403 ? "Administrator access is required for public category administration." : "Categories could not be loaded."} <Button variant="secondary" onClick={() => void categories.refetch()}>Retry categories</Button></p> : <><ul className={styles.list}>{categories.data.items.map(category => <li key={category.id}><span>{category.name} · {category.isHidden ? "Hidden" : category.scope === "private" ? "Private" : "Public"}</span><div className={styles.actions}>{(admin && category.creatorUserId !== viewer || category.scope === "private") && <Button variant="secondary" disabled={!active} onClick={() => setSelected(category)}>{admin ? "Manage" : "Rename"} {category.name}</Button>}{!admin && category.scope === "public" && !category.isSeeded && <ReportControl target={{ type: "category", id: category.id, authorId: category.creatorUserId ?? "" }} />}</div></li>)}</ul>{!categories.data.items.length && <p>No categories match this search.</p>}<Pagination page={page} totalPages={categories.data.totalPages} label="Category pages" onPageChange={page => { setPage(page); setSelected(null); }} disabled={!active} /></>}
 {selected && <CategoryEditor key={`${selected.id}:${admin}`} category={selected} admin={admin} viewer={viewer} active={active} targets={categories.data?.items} onSaved={refresh} />}
 </div>;
}
function CategoryEditor({ category, admin, active, onSaved, targets = [] }: CategoryManagementEditorProps) {
 const [name, setName] = useState(category.name); const [reason, setReason] = useState(""); const [targetId, setTargetId] = useState(""); const [error, setError] = useState(""); const write = useCollectionWrite(); const blocked = !active || write.pending || write.outcomeUnknown || write.error instanceof ApiError && write.error.status === 409;
 const mutate = async (action: "rename" | "merge" | "hide" | "restore") => {
  if (blocked) return; setError(""); if (admin && !reason.trim()) { setError("Enter an administrator reason for the audit history."); return; }
  const target = targets.find(c => c.id === targetId); if (action === "merge" && !target) { setError("Choose an active public target category."); return; }
  const body = action === "rename" ? { expectedRevision: category.revision, name: name.trim(), reason: admin ? reason.trim() : null } : action === "merge" ? { expectedRevision: category.revision, targetId, targetExpectedRevision: target!.revision, reason: reason.trim() } : { expectedRevision: category.revision, reason: reason.trim() };
  const result = await write.run(signal => apiRequest<Category>(admin ? `moderation/categories/${category.id}/${action}` : `categories/${category.id}`, { method: admin ? "POST" : "PATCH", body, signal })); if (result) onSaved();
 };
 return <section className={styles.section} aria-label={`Manage ${category.name}`}><h2>{category.name}</h2><div className={styles.field}><label htmlFor="managed-category-name">Category name</label><input id="managed-category-name" value={name} maxLength={100} onChange={e => setName(e.target.value)} disabled={blocked} /></div>
 {admin && <div className={styles.field}><label htmlFor="category-admin-reason">Administrator reason</label><textarea id="category-admin-reason" value={reason} maxLength={1000} onChange={e => setReason(e.target.value)} disabled={blocked} /></div>}
 <Button type="button" disabled={blocked || !name.trim()} onClick={() => void mutate("rename")}>Rename category</Button>
 {admin && !category.isSeeded && <><Button type="button" variant="secondary" disabled={blocked} onClick={() => void mutate(category.isHidden ? "restore" : "hide")}>{category.isHidden ? "Restore category" : "Hide category"}</Button><div className={styles.field}><label htmlFor="category-merge-target">Merge into public category</label><Select id="category-merge-target" value={targetId} onChange={e => setTargetId(e.target.value)} disabled={blocked}><option value="">Choose an active target</option>{targets.filter(c => c.id !== category.id && !c.isHidden && !c.isSeeded).map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</Select></div><p className={styles.hint}>Merging moves items to the selected category and keeps old category links working. Private categories and other private items are unaffected.</p><Button type="button" variant="secondary" disabled={blocked || !targetId} onClick={() => void mutate("merge")}>Merge category</Button></>}
 {error && <p role="alert" className={styles.error}>{error}</p>}{write.error && <p role="alert" className={styles.error}>{write.error instanceof ApiError && write.error.status === 403 ? "This change requires an administrator who did not create this public category." : "The change could not be confirmed. Reload categories before another action."}</p>}<Button type="button" variant="secondary" disabled={write.pending} onClick={onSaved}>Close and reload categories</Button>
 </section>;
}
