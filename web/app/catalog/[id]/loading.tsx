import { LoadingState } from "@/components/ui/loading-state";
import styles from "@/features/catalog/components/media-detail-screen.module.css";
export default function Loading() {
  return <div className={styles.screen}><LoadingState layout="detail" label="Loading title…" /></div>;
}
