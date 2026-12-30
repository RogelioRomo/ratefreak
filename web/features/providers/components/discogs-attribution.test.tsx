// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { DiscogsAttribution } from "./discogs-attribution";

it("links adjacent attribution to the exact master without nofollow", () => {
  render(<DiscogsAttribution id="13814" />);
  const link = screen.getByRole("link", { name: "Data provided by Discogs." });
  expect(link).toHaveAttribute("href", "https://www.discogs.com/master/13814");
  expect(link.getAttribute("rel")).not.toContain("nofollow");
});
it("does not construct source links from malformed IDs", () => {
  const { container } = render(<DiscogsAttribution id="../bad" />);
  expect(container).toBeEmptyDOMElement();
});
