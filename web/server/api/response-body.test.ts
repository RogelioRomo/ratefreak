import { expect, it } from "vitest";
import { readResponseBody, UpstreamResponseTooLarge } from "./response-body";

const signal = () => new AbortController().signal;

it("accepts a chunked body exactly at the limit", async () => {
  const response = new Response(new ReadableStream({ start(controller) {
    controller.enqueue(new Uint8Array([1, 2]));
    controller.enqueue(new Uint8Array([3, 4]));
    controller.close();
  } }));
  expect(await readResponseBody(response, signal(), 4)).toEqual(new Uint8Array([1, 2, 3, 4]));
});

it.each([undefined, "1", "invalid"])("counts actual bytes with content-length %s and cancels overflow", async length => {
  let cancelled = false;
  const headers: HeadersInit = length === undefined ? {} : { "Content-Length": length };
  const response = new Response(new ReadableStream({ start(controller) {
    controller.enqueue(new Uint8Array([1, 2, 3]));
    controller.enqueue(new Uint8Array([4, 5]));
  }, cancel() { cancelled = true; } }), { headers });
  await expect(readResponseBody(response, signal(), 4)).rejects.toBeInstanceOf(UpstreamResponseTooLarge);
  expect(cancelled).toBe(true);
  expect(response.body!.locked).toBe(false);
});

it("rejects an oversized declared body without reading it", async () => {
  let cancelled = false;
  const response = new Response(new ReadableStream({ cancel() { cancelled = true; } }), { headers: { "Content-Length": "5" } });
  await expect(readResponseBody(response, signal(), 4)).rejects.toBeInstanceOf(UpstreamResponseTooLarge);
  expect(cancelled).toBe(true);
});

it("cancels a stalled body when its timeout or caller signal aborts", async () => {
  const controller = new AbortController();
  let cancelled = false;
  const response = new Response(new ReadableStream({ cancel() { cancelled = true; } }));
  const result = readResponseBody(response, controller.signal);
  const aborted = expect(result).rejects.toMatchObject({ name: "TimeoutError" });
  controller.abort(new DOMException("Timed out", "TimeoutError"));
  await aborted;
  expect(cancelled).toBe(true);
  expect(response.body!.locked).toBe(false);
});

it("rejects stream failures without returning partial content", async () => {
  const response = new Response(new ReadableStream({ start(controller) { controller.error(new Error("failed")); } }));
  await expect(readResponseBody(response, signal())).rejects.toThrow("failed");
  expect(response.body!.locked).toBe(false);
});
