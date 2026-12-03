import type { LoadingStateProps } from "./interfaces/loading-state-props";
import { SkeletonContent } from "./skeleton-content";
import styles from "./feedback.module.css";

export function LoadingState({ label = "Loading…", layout }: LoadingStateProps) {
  return <div className={layout ? styles.loading : styles.state}>
    <p className={styles.loadingLabel} role="status">{label}</p>
    {layout && <div aria-busy="true"><SkeletonContent layout={layout} /></div>}
  </div>;
}
