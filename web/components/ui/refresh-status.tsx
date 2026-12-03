import styles from "./feedback.module.css";
export function RefreshStatus({ active, label = "Refreshing…" }: { active: boolean; label?: string }) {
  return active ? <p className={styles.refresh} role="status">{label}</p> : null;
}
