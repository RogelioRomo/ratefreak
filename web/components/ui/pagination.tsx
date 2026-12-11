"use client";
import Link from "next/link";
import type { MouseEventHandler } from "react";
import { IconChevronLeft, IconChevronRight, IconChevronsLeft, IconChevronsRight } from "@tabler/icons-react";
import styles from "./pagination.module.css";

type PaginationProps = { page: number; totalPages?: number; label: string; disabled?: boolean; className?: string; onNavigate?: MouseEventHandler<HTMLAnchorElement> } & ({ href: (page: number) => string; onPageChange?: never } | { href?: never; onPageChange: (page: number) => void });
export function Pagination({ page, totalPages = 1, label, disabled, className, href, onPageChange, onNavigate }: PaginationProps) {
  const controls = [
    { name: "First page", target: 1, Icon: IconChevronsLeft, unavailable: page <= 1 },
    { name: "Previous page", target: page - 1, Icon: IconChevronLeft, unavailable: page <= 1 },
    { name: "Next page", target: page + 1, Icon: IconChevronRight, unavailable: page >= totalPages },
    { name: "Last page", target: totalPages, Icon: IconChevronsRight, unavailable: page >= totalPages },
  ];
  return <nav className={[styles.pagination, className].filter(Boolean).join(" ")} aria-label={label}>
    {controls.map(({ name, target, Icon, unavailable }, index) => <span key={name} className={styles.slot}>
      {index === 2 && <span className={styles.status}>Page {page} of {totalPages}</span>}
      {href && !disabled && !unavailable ? <Link href={href(target)} aria-label={name} title={name} onClick={onNavigate}><Icon size={20} aria-hidden="true" /></Link> : <button type="button" aria-label={name} title={name} disabled={disabled || unavailable} onClick={() => onPageChange?.(target)}><Icon size={20} aria-hidden="true" /></button>}
    </span>)}
  </nav>;
}
