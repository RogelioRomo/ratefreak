// @vitest-environment jsdom
import { act, renderHook } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { useCurrentDiscogs } from "./use-current-discogs";
afterEach(() => vi.useRealTimers());
it("expires retained selection/dialog state independently of the query cache", () => {
  vi.useFakeTimers(); vi.setSystemTime(new Date("2026-12-30T00:00:00Z"));
  const selection = { id: "local-id", title: "Nevermind", discogsSource: { id: "13814", expiresAt: "2026-12-30T04:00:00Z" } };
  const { result } = renderHook(() => useCurrentDiscogs(selection));
  expect(result.current.title).toBe("Nevermind");
  act(() => { vi.advanceTimersByTime(4 * 60 * 60 * 1000 + 1); });
  expect(result.current.title).toBe("Unavailable Discogs album");
  expect(result.current.discogsSource).toBeNull(); expect(selection.title).toBe("Nevermind");
});
