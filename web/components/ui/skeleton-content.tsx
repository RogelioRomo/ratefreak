import type { SkeletonLayout } from "./interfaces/loading-state-props";
import styles from "./skeleton.module.css";

function Lines() {
  return <div className={styles.lines}><span className={styles.title} /><span /><span className={styles.short} /></div>;
}

/** Decorative geometry only: the owning LoadingState provides the announcement. */
export function SkeletonContent({ layout }: { layout: SkeletonLayout }) {
  if (layout === "detail") return <div aria-hidden="true" className={styles.detail}>
    <div className={styles.artwork} /><div className={styles.description}><Lines /><Lines /><Lines /></div>
  </div>;
  if (layout === "profile") return <div aria-hidden="true" className={styles.profile}><div className={styles.avatar} /><Lines /><Lines /></div>;
  const grid = layout === "recent" || layout === "catalog" || layout === "discovery";
  const library = layout === "library" || layout === "history";
  return <div aria-hidden="true" className={grid ? `${styles.grid} ${layout === "recent" ? styles.recent : ""} ${layout === "discovery" ? styles.discovery : ""}` : styles.list}>
    {Array.from({ length: layout === "recent" ? 6 : grid ? 8 : 3 }, (_, index) => <div key={index} className={grid ? styles.card : library ? styles.libraryRow : layout === "feed" ? styles.feedRow : styles.row}>
      {(grid || library || layout === "feed") && <div className={styles.artwork} />}<Lines />
    </div>)}
  </div>;
}
