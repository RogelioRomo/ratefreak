import { expect, it } from "vitest";
import { parseDiscovery, discoveryHref, discoveryParams } from "./filters";
import { safeDiscoveryReturnTo } from "./discovery-return-to";
import { providerKeys } from "../hooks/use-providers";
import type { ProviderCapability, ProviderFilters } from "../interfaces/provider";

const capabilities: ProviderCapability[] = [{ name: "musicbrainz", enabled: true, supportedTypes: ["album", "song"], attribution: "MusicBrainz", attributionUrl: "https://musicbrainz.org" }];

it.each(["album", "song"])("preserves both fields in %s pagination and login continuations", type => {
  const state = parseDiscovery(new URLSearchParams({ provider: "musicbrainz", type, q: " Time ", artist: " Pink Floyd ", page: "2", artwork: "all" }), capabilities);
  expect(state).toMatchObject({ submitted: true, error: null, filters: { q: "Time", artist: "Pink Floyd", type, page: 2, artworkOnly: false } });
  const href = discoveryHref({ ...state.filters!, page: 3 });
  expect(href).toContain("artist=Pink+Floyd"); expect(href).toContain("page=3"); expect(href).toContain("artwork=all");
  expect(safeDiscoveryReturnTo(href)).toBe(href);
});

it("allows artist-only searches without interpreting an initial blank form as submitted", () => {
  expect(parseDiscovery(new URLSearchParams("provider=musicbrainz"), capabilities).submitted).toBe(false);
  expect(parseDiscovery(new URLSearchParams("provider=musicbrainz&artist=Pink+Floyd"), capabilities)).toMatchObject({ submitted: true, error: null, filters: { artist: "Pink Floyd", q: "" } });
});

it.each(["q=&artist=", "q=Time&artist=A&artist=B", "artist=%0A", `artist=${"x".repeat(201)}`])("rejects invalid music filters %s", query => {
  expect(parseDiscovery(new URLSearchParams(`provider=musicbrainz&${query}`), capabilities).error).toBeTruthy();
});

it("separates React Query results by artist without treating artwork options as a new API request", () => {
  const filters: ProviderFilters = { provider: "musicbrainz", type: "song", q: "Time", page: 1, artist: "Pink Floyd" };
  expect(providerKeys.search(filters)).not.toEqual(providerKeys.search({ ...filters, artist: "David Bowie" }));
  expect(providerKeys.search(filters)).toEqual(providerKeys.search({ ...filters, artworkOnly: false }));
  expect(discoveryParams(filters).get("artist")).toBe("Pink Floyd");
});
