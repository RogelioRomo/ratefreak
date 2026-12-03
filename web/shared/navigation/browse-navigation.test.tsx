// @vitest-environment jsdom
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { BrowseLink, useBrowseRestoration } from "./browse-navigation";
function Results({ ready }: { ready: boolean }) {
  useBrowseRestoration("/catalog?q=return", ready);
  return <BrowseLink href="/catalog/title" source="/catalog?q=return">A title</BrowseLink>;
}
it("restores the result position and focus only after results are available", async () => {
  vi.stubGlobal("scrollY", 680);
  const scroll = vi.fn(); vi.stubGlobal("scrollTo", scroll);
  const view = render(<Results ready={false} />);
  fireEvent.click(screen.getByRole("link"), { ctrlKey: true });
  view.rerender(<Results ready />);
  await act(() => new Promise(resolve => setTimeout(resolve, 50)));
  expect(scroll).not.toHaveBeenCalled();
  view.rerender(<Results ready={false} />);
  fireEvent.click(screen.getByRole("link"));
  expect(scroll).not.toHaveBeenCalled();
  view.rerender(<Results ready />);
  await waitFor(() => expect(scroll).toHaveBeenCalledWith(0, 680));
  expect(screen.getByRole("link")).toHaveFocus();
});
