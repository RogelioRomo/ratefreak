import { IconArrowLeft } from "@tabler/icons-react";
import Link from "next/link";
import type { ReactNode } from "react";
import styles from "./feedback.module.css";
export function MissingState({ title, description, href, linkLabel, children, headingLevel = 1 }: {
  title: string; description: string; href: string; linkLabel: string; children?: ReactNode; headingLevel?: 1 | 2;
}) {
  const Heading = headingLevel === 1 ? "h1" : "h2";
  return <section className={styles.missing}>
    <Heading>{title}</Heading><p>{description}</p>
    <div className={styles.recovery}><Link href={href}>{linkLabel.startsWith("Back to ") && <IconArrowLeft size={18} aria-hidden="true" />}{linkLabel}</Link>{children}</div>
  </section>;
}
