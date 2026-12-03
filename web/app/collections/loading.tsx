import { LoadingState } from "@/components/ui/loading-state";
import styles from "@/features/collections/components/collections.module.css";
export default function Loading() {
  return <div className={styles.screen}><header className={styles.heading}><h1>Collections.</h1></header><LoadingState layout="list" label="Loading collections…" /></div>;
}
