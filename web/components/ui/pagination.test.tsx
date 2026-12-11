// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { Pagination } from "./pagination";
it("links to the API's first, previous, next and final pages", () => {
  render(<Pagination page={3} totalPages={8} label="Result pages" href={page => `/items?page=${page}`} />);
  expect(screen.getByText("Page 3 of 8")).toBeVisible();
  for (const [name, page] of [["First page", 1], ["Previous page", 2], ["Next page", 4], ["Last page", 8]] as const)
    expect(screen.getByRole("link", { name })).toHaveAttribute("href", `/items?page=${page}`);
});
it("disables unavailable directions and supports local page state", () => {
  const change = vi.fn();
  render(<Pagination page={1} totalPages={4} label="Result pages" onPageChange={change} />);
  expect(screen.getByRole("button", { name: "First page" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Previous page" })).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "Last page" }));
  expect(change).toHaveBeenCalledWith(4);
});
