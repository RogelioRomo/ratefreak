import { LoadingState } from "@/components/ui/loading-state";
import styles from "@/features/personal/components/personal.module.css";
export default function Loading() {
  return <div className={styles.screen}><header className={styles.heading}><h1>Your history.</h1></header><LoadingState layout="history" label="Loading your history…" /></div>;
}
