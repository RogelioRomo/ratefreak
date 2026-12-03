import { LoadingState } from "@/components/ui/loading-state";
import styles from "@/features/catalog/components/catalog-screen.module.css";
export default function Loading() {
  return <div className={styles.screen}><header className={styles.heading}><h1>The catalog.</h1></header><LoadingState layout="catalog" label="Loading catalog…" /></div>;
}
