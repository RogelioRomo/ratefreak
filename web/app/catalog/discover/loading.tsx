import { LoadingState } from "@/components/ui/loading-state";
import styles from "@/features/providers/components/providers.module.css";
export default function Loading() {
  return <div className={styles.screen}><header className={styles.heading}><h1>Find your next title.</h1></header><LoadingState layout="discovery" label="Loading discovery…" /></div>;
}
