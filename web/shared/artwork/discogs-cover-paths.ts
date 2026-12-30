// Discogs signs these URLs; pass them through unchanged and never optimize or proxy them.
export function isDiscogsCover(reference: string): boolean {
  return reference.length <= 2048 && reference === reference.trim()
    && /^https:\/\/i\.discogs\.com\/[A-Za-z0-9_/:,=-]+\.(?:jpe?g|png|webp)$/.test(reference);
}
