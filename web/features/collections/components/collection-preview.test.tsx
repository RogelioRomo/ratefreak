// @vitest-environment jsdom
import { act, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { CollectionPreview } from "./collection-preview";
import { id, mount } from "./test-support";
import type { CollectionItemPage } from "../interfaces/contents";

it("previews only the first five entries and hides cached artwork while paused", async () => {
  const page: CollectionItemPage = { items: Array.from({ length: 6 }, (_, i) => ({
    id: String(i), mediaItemId: String(i), position: i, createdAt: "2026-01-01", updatedAt: "2026-01-01",
    media: { id: String(i), title: `Title ${i}`, type: "movie", imageReference: null, releaseDate: null },
  })), page: 1, pageSize: 20, totalCount: 6 };
  const view = mount(<CollectionPreview id={id} viewer="owner" revision={1} active={false} />);
  await act(async () => { view.client.setQueryData(["collections", "owner", "items", id, 1, 1], page); });
  expect(screen.queryByLabelText("First five titles")).toBeNull();
});

it("loads the collection's first page and limits its artwork stack to five", async () => {
  const fetcher = vi.fn<typeof fetch>(async () => Response.json({ items: Array.from({ length: 6 }, (_, i) => ({
    id: `entry-${i}`, mediaItemId: `media-${i}`, position: i, createdAt: "2026-01-01", updatedAt: "2026-01-01",
    media: { id: `media-${i}`, title: `Title ${i}`, type: "movie", imageReference: null, releaseDate: null },
  })), page: 1, pageSize: 20, totalCount: 6 }));
  vi.stubGlobal("fetch", fetcher);
  mount(<CollectionPreview id={id} viewer="owner" revision={1} active />);
  const stack = await screen.findByLabelText("First five titles");
  expect(stack.children).toHaveLength(5);
  await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
  expect(String(fetcher.mock.calls[0]?.[0])).toContain(`/collections/${id}/items?page=1`);
});
