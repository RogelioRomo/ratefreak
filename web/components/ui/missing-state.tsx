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
    <div className={styles.recovery}><Link data-back-link={linkLabel.startsWith("Back to ") || undefined} aria-label={linkLabel} href={href}>{linkLabel.startsWith("Back to ") && <IconArrowLeft size={18} aria-hidden="true" />}<span data-back-label={linkLabel.startsWith("Back to ") || undefined}>{linkLabel}</span></Link>{children}</div>
  </section>;
}
