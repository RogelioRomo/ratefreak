import { LoadingState } from "@/components/ui/loading-state";
import styles from "@/features/collections/components/collections.module.css";
export default function Loading() {
  return <div className={styles.screen}><LoadingState layout="list" label="Loading collection…" /></div>;
}
