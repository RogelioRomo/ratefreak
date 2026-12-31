"use client";
import { useEffect } from "react";
import type { QueryClient } from "@tanstack/react-query";
import { expireDiscogsData } from "../query/discogs-expiry";

export function useDiscogsExpiry(client: QueryClient) {
  useEffect(() => {
    let cleaning = false;
    const sweep = () => {
      if (cleaning) return;
      cleaning = true;
      try {
        for (const query of client.getQueryCache().getAll()) {
          const current = query.state.data;
          const next = expireDiscogsData(current, Date.now());
          if (next !== current) {
            client.setQueryData(query.queryKey, next);
            void client.invalidateQueries({ queryKey: query.queryKey, exact: true });
          }
        }
      } finally { cleaning = false; }
    };
    // Also sanitize newly received data and tabs resuming after browser suspension.
    const unsubscribe = client.getQueryCache().subscribe(sweep);
    const timer = window.setInterval(sweep, 30_000);
    document.addEventListener("visibilitychange", sweep);
    window.addEventListener("focus", sweep);
    sweep();
    return () => { unsubscribe(); window.clearInterval(timer); document.removeEventListener("visibilitychange", sweep); window.removeEventListener("focus", sweep); };
  }, [client]);
}
