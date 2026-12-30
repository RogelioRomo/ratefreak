"use client";

import { useDiscogsExpiry } from "@/features/providers/hooks/use-discogs-expiry";
import { useState } from "react";
import { QueryClientProvider } from "@tanstack/react-query";
import type { ChildrenProps } from "@/shared/interfaces/children-props";
import { createQueryClient } from "@/shared/query/create-query-client";

export function Providers({ children }: ChildrenProps) {
  const [client] = useState(createQueryClient);
  useDiscogsExpiry(client);
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}
