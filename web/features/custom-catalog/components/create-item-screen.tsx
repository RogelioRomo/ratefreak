"use client";
import Link from "next/link";
import { IconArrowLeft } from "@tabler/icons-react";
import { CollectionSession } from "@/features/collections/components/collection-session";
import { ItemEditor } from "./item-editor";
import styles from "./custom-catalog.module.css";
export function CreateItemScreen() {
  return <div className={styles.screen}><Link data-back-link="true" aria-label="Back to catalog" className={`${styles.link} ${styles.back}`} href="/catalog"><IconArrowLeft size={18} aria-hidden="true" /><span data-back-label="true">Back to catalog</span></Link><header className={styles.heading}><h1>Something worth rating.</h1><p>A flower, a book, a favourite place. Give it a name and category, then make it your own.</p><p>After creating your item, open My items and choose Manage item to upload an image.</p></header><CollectionSession subject="catalog items" requireAccount returnTo="/catalog/new">{({ viewer, active }) => <ItemEditor viewer={viewer} active={active} />}</CollectionSession></div>;
}
