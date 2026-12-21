// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { PageActions } from "./page-actions";

it("opens actions and dismisses with Escape, outside click, or a selection", () => {
  render(<><PageActions label="Catalog actions"><a href="#create">Create an item</a></PageActions><button>Outside</button></>);
  const toggle = screen.getByRole("button", { name: "Catalog actions" });
  expect(toggle).toHaveAttribute("aria-expanded", "false");
  fireEvent.click(toggle);
  expect(toggle).toHaveAttribute("aria-expanded", "true");
  fireEvent.keyDown(screen.getByRole("link"), { key: "Escape" });
  expect(toggle).toHaveAttribute("aria-expanded", "false");
  expect(toggle).toHaveFocus();
  fireEvent.click(toggle);
  fireEvent.pointerDown(screen.getByRole("button", { name: "Outside" }));
  expect(toggle).toHaveAttribute("aria-expanded", "false");
  fireEvent.click(toggle);
  fireEvent.click(screen.getByRole("link"));
  expect(toggle).toHaveAttribute("aria-expanded", "false");
});
