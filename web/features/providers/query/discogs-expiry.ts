interface Snapshot { id: string; expiresAt: string }
export function discogsSnapshot(value: unknown): Snapshot | null {
  if (!value || typeof value !== "object") return null;
  const data = value as Record<string, unknown>;
  const source = data.discogsSource;
  if (!source || typeof source !== "object") return null;
  const { id, expiresAt } = source as Record<string, unknown>;
  return typeof id === "string" && typeof expiresAt === "string" ? { id, expiresAt } : null;
}

// Preserve user opinions and relationships while expiring only provider-owned fields.
export function expireDiscogsData(value: unknown, now: number): unknown {
  if (!value || typeof value !== "object") return value;
  const source = discogsSnapshot(value);
  if (source && (!Number.isFinite(Date.parse(source.expiresAt)) || Date.parse(source.expiresAt) <= now)) {
    return { ...value, title: "Unavailable Discogs album", description: null, releaseDate: null, imageReference: null, metadata: {}, discogsSource: null };
  }
  if (Array.isArray(value)) {
    const items = value.map(item => expireDiscogsData(item, now));
    return items.some((item, i) => item !== value[i]) ? items : value;
  }
  let changed = false;
  const entries = Object.entries(value).map(([key, item]) => {
    const next = expireDiscogsData(item, now);
    changed ||= next !== item;
    return [key, next];
  });
  return changed ? Object.fromEntries(entries) : value;
}
