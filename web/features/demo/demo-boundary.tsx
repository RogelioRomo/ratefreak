"use client";
import { useEffect, useState } from "react";
import { createQueryClient } from "@/shared/query/create-query-client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { LoadingState } from "@/components/ui/loading-state";
import { ReadErrorState } from "@/components/ui/read-error-state";
import { apiRequest } from "@/shared/api/request";
import type { ChildrenProps } from "@/shared/interfaces/children-props";
import { DemoContext, useDemo } from "./demo-context";
import styles from "./demo.module.css";

export const selfHostingGuide = "https://github.com/RogelioRomo/ratefreak/blob/main/docs/self-hosting.md";

export function DemoBoundary({ children }: ChildrenProps) {
  // Identity transitions clear the application query client. Keep mode discovery
  // independent so normal sign-in cannot unmount its own transition pipeline.
  const [client] = useState(createQueryClient);
  useEffect(() => { client.mount(); return () => client.unmount(); }, [client]);
  const capabilities = useQuery({ queryKey: ["demo-capabilities"], queryFn: async ({ signal }) => {
    const response = await apiRequest<{ demoMode: boolean }>("demo/capabilities", { signal });
    if (typeof response.demoMode !== "boolean") throw new Error("Invalid demo capabilities.");
    return response;
  }, staleTime: Infinity, retry: false }, client);
  if (capabilities.isPending) return <LoadingState label="Checking application mode…" />;
  if (capabilities.isError) return <ReadErrorState error={capabilities.error} title="Application unavailable." description="We couldn’t check application mode. Please try again." onRetry={() => void capabilities.refetch()} />;
  return <DemoContext value={capabilities.data.demoMode}>{children}</DemoContext>;
}

export function DemoNotice() {
  const demo = useDemo();
  return demo ? <aside role="note" aria-label="Read-only demo" className={styles.notice}>
    This read-only demo shows sample content and a selection of RateFreak’s features. To explore the full app, <a href={selfHostingGuide}>host your own instance</a>.
  </aside> : null;
}

// An allowlist also keeps future private/editor pages from mounting in the demo.
export function DemoPageBoundary({ children }: ChildrenProps) {
  const demo = useDemo();
  const pathname = usePathname();
  const readable = /^(?:\/|\/credits|\/catalog|\/catalog\/[0-9a-f-]{36}|\/collections|\/collections\/[0-9a-f-]{36}(?:\/items\/[0-9a-f-]{36})?|\/reviews\/[0-9a-f-]{36}|\/users\/[a-z0-9_]{3,30})\/?$/i.test(pathname);
  if (!demo || readable) return children;
  return <section className={styles.unavailable}><h1>Explore the read-only demo.</h1><p>Accounts and editing are unavailable here. Browse the fictional sample content, or host your own instance to explore the full app.</p><p><Link href="/catalog">Browse sample titles</Link> · <a href={selfHostingGuide}>Self-hosting guide</a></p></section>;
}
