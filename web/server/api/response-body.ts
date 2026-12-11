import "server-only";

// Includes the API's bounded 5 MiB artwork responses. ZIP exports have their
// own streaming path and 256 MiB limit instead of entering this buffer.
export const maxResponseBytes = 8 * 1024 * 1024;

export class UpstreamResponseTooLarge extends Error {
  constructor() { super("The API response is too large."); }
}

export async function readResponseBody(response: Response, signal: AbortSignal, limit = maxResponseBytes): Promise<Uint8Array<ArrayBuffer>> {
  signal.throwIfAborted();
  if (Number(response.headers.get("content-length")) > limit) {
    void response.body?.cancel().catch(() => {});
    throw new UpstreamResponseTooLarge();
  }
  if (!response.body) return new Uint8Array();
  const reader = response.body.getReader();
  const cancel = () => { void reader.cancel(signal.reason).catch(() => {}); };
  signal.addEventListener("abort", cancel, { once: true });
  const chunks: Uint8Array[] = [];
  let size = 0;
  let complete = false;
  try {
    while (true) {
      const { done, value } = await reader.read();
      signal.throwIfAborted();
      if (done) { complete = true; break; }
      if (value.byteLength > limit - size) throw new UpstreamResponseTooLarge();
      size += value.byteLength;
      chunks.push(value);
    }
    const body = new Uint8Array(size);
    let offset = 0;
    for (const chunk of chunks) { body.set(chunk, offset); offset += chunk.byteLength; }
    return body;
  } finally {
    signal.removeEventListener("abort", cancel);
    if (!complete) void reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}
