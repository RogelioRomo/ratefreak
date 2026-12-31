"use client";
import { useEffect, useState } from "react";
import { discogsSnapshot, expireDiscogsData } from "../query/discogs-expiry";

// Local form/dialog state is independent of React Query; retain its source and expire its display too.
export function useCurrentDiscogs<T>(value: T): T {
  const [now, setNow] = useState(Date.now);
  const expiry = discogsSnapshot(value)?.expiresAt;
  useEffect(() => {
    if (!expiry) return;
    const refresh = () => setNow(Date.now());
    const remaining = Date.parse(expiry) - Date.now();
    const timer = window.setTimeout(refresh, Number.isFinite(remaining) ? Math.max(1, Math.min(remaining + 1, 2_147_483_647)) : 1);
    document.addEventListener("visibilitychange", refresh);
    window.addEventListener("focus", refresh);
    return () => { window.clearTimeout(timer); document.removeEventListener("visibilitychange", refresh); window.removeEventListener("focus", refresh); };
  }, [expiry]);
  return expireDiscogsData(value, now) as T;
}
