import { describe, expect, it } from "vitest";
import { expireDiscogsData } from "./discogs-expiry";

describe("Discogs snapshot expiry", () => {
  const source = { id: "13814", expiresAt: "2026-12-30T04:00:00Z" };
  const media = { id: "local-id", title: "Nevermind", description: null, releaseDate: null, imageReference: null, metadata: { artistCredit: "Nirvana", discogsSource: source }, discogsSource: source };
  it("expires nested catalog fields while preserving ratings and list membership", () => {
    const data = { items: [{ id: "membership", media, score: 4, position: 3, note: "My note" }] };
    const result = expireDiscogsData(data, Date.parse(source.expiresAt)) as typeof data;
    expect(result.items[0]).toMatchObject({ id: "membership", score: 4, position: 3, note: "My note", media: { id: "local-id", title: "Unavailable Discogs album", metadata: {}, discogsSource: null } });
    expect(data.items[0].media.title).toBe("Nevermind");
  });
  it("leaves fresh snapshots and unrelated provider data unchanged", () => {
    const data = { items: [media, { title: "MusicBrainz album" }] };
    expect(expireDiscogsData(data, Date.parse(source.expiresAt) - 1)).toBe(data);
  });
});
