import { LoadingState } from "@/components/ui/loading-state";
import styles from "@/features/comments/components/comments.module.css";
export default function Loading() {
  return <div className={styles.screen}><header className={styles.heading}><h1>Review discussion.</h1></header><LoadingState layout="feed" label="Loading discussion…" /></div>;
}
