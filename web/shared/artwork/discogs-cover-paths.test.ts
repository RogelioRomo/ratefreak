import { expect, it } from "vitest";
import { isDiscogsCover } from "./discogs-cover-paths";
const cover = "https://i.discogs.com/signature/rs:fit/g:sm/q:90/h:600/w:600/cover.jpeg";
it("accepts direct signed Discogs raster image URLs without changing them", () => {
  expect(isDiscogsCover(cover)).toBe(true);
});
it.each([
  "http://i.discogs.com/signature/cover.jpg",
  "https://evil.test/cover.jpg",
  "https://i.discogs.com.evil.test/signature/cover.jpg",
  "https://i.discogs.com@evil.test/cover.jpg",
  "https://i.discogs.com:443/signature/cover.jpg",
  "https://i.discogs.com/signature/cover.svg",
  "https://i.discogs.com/signature/cover.jpg?target=http://localhost",
  "https://i.discogs.com/signature/cover.jpg#fragment",
  "https://i.discogs.com/signature/cover.jpg\n",
  "https://i.discogs.com/../cover.jpg",
])("rejects noncanonical source %s", reference => expect(isDiscogsCover(reference)).toBe(false));
