import { expect, it } from "vitest";
import { availableProviders, parseDiscovery } from "./filters";
import { providerIdentity, previewHref } from "./identity";
import type { ProviderCapability } from "../interfaces/provider";
const providers: ProviderCapability[] = [
  { name: "musicbrainz", enabled: true, supportedTypes: ["album", "song"], attribution: "MusicBrainz", attributionUrl: "https://musicbrainz.org" },
  { name: "discogs", enabled: true, supportedTypes: ["album"], attribution: "Discogs", attributionUrl: "https://www.discogs.com" },
];
it("lists Discogs separately ahead of the MusicBrainz backup", () => {
  expect(availableProviders(providers).map(p => p.name)).toEqual(["discogs", "musicbrainz"]);
  const state = parseDiscovery(new URLSearchParams("provider=discogs&type=album&q=Nevermind"), providers);
  expect(state.error).toBeNull(); expect(state.filters).toMatchObject({ provider: "discogs", type: "album", q: "Nevermind" });
});
it("uses master IDs for album previews and refuses Discogs song identities", () => {
  const identity = providerIdentity("discogs", "album", "013814");
  expect(identity).toEqual({ provider: "discogs", type: "album", externalId: "13814" });
  expect(previewHref(identity!)).toBe("/catalog/discover/discogs/album/13814");
  expect(providerIdentity("discogs", "song", "13814")).toBeNull();
});
