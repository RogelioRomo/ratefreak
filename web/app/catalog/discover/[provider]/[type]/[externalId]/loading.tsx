import { LoadingState } from "@/components/ui/loading-state";
import styles from "@/features/providers/components/providers.module.css";
export default function Loading() {
  return <div className={styles.screen}><LoadingState layout="detail" label="Loading preview…" /></div>;
}
