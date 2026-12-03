import { LoadingState } from "@/components/ui/loading-state";
import styles from "@/features/personal/components/personal.module.css";
export default function Loading() {
  return <div className={styles.screen}><header className={styles.heading}><h1>Your library.</h1></header><LoadingState layout="library" label="Loading your library…" /></div>;
}
