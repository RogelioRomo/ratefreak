import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { proxyRequest } from "./proxy";
import { maxResponseBytes } from "./response-body";

const fetchMock = vi.fn<typeof fetch>();
const makeRequest = (path = "users/me", init?: RequestInit) => new Request(`http://web.test/api/v1/${path}`, init);

beforeEach(() => {
  vi.stubEnv("RATEFREAK_API_URL", "http://api.test:5080");
  vi.stubEnv("NODE_ENV", "development");
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockReset();
});
afterEach(() => vi.useRealTimers());

describe("proxy isolation", () => {
  it("rejects oversized upstream responses, cancels work and withholds cookies", async () => {
    let cancelled = false;
    fetchMock.mockResolvedValue(new Response(new ReadableStream({ cancel() { cancelled = true; } }), {
      headers: { "Content-Length": String(maxResponseBytes + 1), "Set-Cookie": "ratefreak.session=unexpected" },
    }));
    const response = await proxyRequest(makeRequest(), ["users", "me"]);
    expect(response.status).toBe(502);
    expect(await response.json()).toMatchObject({ title: "The API response is too large." });
    expect(response.headers.get("Cache-Control")).toBe("no-store");
    expect(response.headers.has("Set-Cookie")).toBe(false);
    expect(cancelled).toBe(true);
    expect(fetchMock.mock.calls[0][1]?.signal?.aborted).toBe(true);
  });

  it.each([200, 401, 429])("relays %i without caching or forwarding identity headers", async (status) => {
    fetchMock.mockResolvedValue(new Response('{"title":"Example"}', {
      status, headers: { "Content-Type": "application/problem+json", "Retry-After": "60", "Content-Length": "19", "Content-Encoding": "gzip" },
    }));
    const response = await proxyRequest(makeRequest("users/me", { headers: {
      Cookie: "ratefreak.session=s; ratefreak.csrf=c; unrelated=secret",
      Authorization: "Bearer spoof", "X-User-Id": "spoof", "X-Forwarded-Host": "evil.test",
    } }), ["users", "me"]);
    expect(response.status).toBe(status);
    expect(await response.json()).toEqual({ title: "Example" });
    expect(response.headers.get("cache-control")).toBe("no-store");
    expect(response.headers.get("retry-after")).toBe("60");
    expect(response.headers.has("content-length")).toBe(false);
    expect(response.headers.has("content-encoding")).toBe(false);
    const [url, options] = fetchMock.mock.calls[0];
    expect(String(url)).toBe("http://api.test:5080/api/v1/users/me");
    expect(options).toMatchObject({ cache: "no-store", redirect: "manual" });
    const headers = new Headers(options?.headers);
    expect(headers.get("cookie")).toBe("ratefreak.session=s; ratefreak.csrf=c");
    for (const name of ["authorization", "x-user-id", "x-forwarded-host", "host"]) expect(headers.has(name)).toBe(false);
  });

  it("preserves separate cookie updates and deletions, including Expires commas", async () => {
    const cookies = [
      "ratefreak.session=s; Path=/; HttpOnly; Secure; SameSite=Lax",
      "ratefreak.csrf=; Path=/; Expires=Thu, 01 Jan 1970 00:00:00 GMT; Max-Age=0; Secure; SameSite=Strict",
    ];
    const headers = new Headers();
    cookies.forEach((cookie) => headers.append("Set-Cookie", cookie));
    fetchMock.mockResolvedValue(new Response("{}", { headers }));
    const response = await proxyRequest(makeRequest(), ["users", "me"]);
    expect(response.headers.getSetCookie()).toEqual(cookies);
  });

  it.each(["auth/unknown", "users/me/extra", "users%2fme", "users/me?target=https://evil.test", "users/%6de"])("rejects unapproved URL %s without fetching", async (path) => {
    const response = await proxyRequest(makeRequest(path), path.split("?", 1)[0].split("/"));
    expect(response.status).toBe(404);
    expect(response.headers.get("cache-control")).toBe("no-store");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("rejects mismatch between request URL and supplied path", async () => {
    expect((await proxyRequest(makeRequest("auth/login"), ["users", "me"])).status).toBe(404);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("rejects every unsupported method locally", async () => {
    for (const method of ["POST", "PUT", "DELETE", "HEAD", "OPTIONS"]) {
      const response = await proxyRequest(makeRequest("users/me", { method, headers: { Origin: "https://evil.test" } }), ["users", "me"]);
      expect(response.status).toBe(405);
      expect(response.headers.get("cache-control")).toBe("no-store");
    }
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("does not follow upstream redirects", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 302, headers: { Location: "https://evil.test" } }));
    const response = await proxyRequest(makeRequest(), ["users", "me"]);
    expect(response.status).toBe(502);
    expect(response.headers.has("location")).toBe(false);
  });

  it("sanitizes network failures and invalid configuration", async () => {
    fetchMock.mockRejectedValue(new TypeError("secret connection details"));
    const failed = await proxyRequest(makeRequest(), ["users", "me"]);
    expect(failed.status).toBe(502);
    expect(await failed.text()).not.toContain("secret");
    vi.stubEnv("RATEFREAK_API_URL", "https://secret:password@api.test");
    const unconfigured = await proxyRequest(makeRequest(), ["users", "me"]);
    expect(unconfigured.status).toBe(503);
    expect(await unconfigured.text()).not.toContain("password");
  });
});

describe("proxy cancellation", () => {
  it("aborts the upstream after ten seconds and returns 504", async () => {
    vi.useFakeTimers();
    let signal: AbortSignal | undefined;
    fetchMock.mockImplementation((_url, options) => new Promise((_resolve, reject) => {
      signal = options?.signal ?? undefined;
      signal?.addEventListener("abort", () => reject(signal?.reason), { once: true });
    }));
    const result = proxyRequest(makeRequest(), ["users", "me"]);
    await vi.advanceTimersByTimeAsync(10_000);
    expect(signal?.aborted).toBe(true);
    expect((await result).status).toBe(504);
    expect(vi.getTimerCount()).toBe(0);
  });

  it("propagates caller cancellation and does not return successful content", async () => {
    const controller = new AbortController();
    fetchMock.mockImplementation((_url, options) => new Promise((_resolve, reject) => {
      options?.signal?.addEventListener("abort", () => reject(options.signal?.reason), { once: true });
    }));
    const result = proxyRequest(makeRequest("users/me", { signal: controller.signal }), ["users", "me"]);
    const assertion = expect(result).rejects.toMatchObject({ name: "AbortError" });
    controller.abort();
    await assertion;
    expect(fetchMock.mock.calls[0][1]?.signal?.aborted).toBe(true);
  });
});

describe("catalog routes", () => {
  const id = "a1111111-1111-1111-1111-111111111111";
  it.each(["media", `media/${id}`])("allows GET %s", async (path) => {
    fetchMock.mockResolvedValue(new Response("{}"));
    expect((await proxyRequest(makeRequest(path), path.split("/"))).status).toBe(200);
  });
  it("forwards only canonical list parameters", async () => {
    fetchMock.mockResolvedValue(new Response("{}"));
    const response = await proxyRequest(makeRequest("media?q=++A+%26+B++&type=movie&page=2&pageSize=20"), ["media"]);
    expect(response.status).toBe(200);
    expect(fetchMock.mock.calls[0][0]).toBe("http://api.test:5080/api/v1/media?q=A+%26+B&type=movie&page=2&pageSize=20");
  });
  it.each(["media?q=a&q=b", "media?unknown=x"])("rejects invalid list query %s", async (path) => {
    expect((await proxyRequest(makeRequest(path), ["media"])).status).toBe(400);
    expect(fetchMock).not.toHaveBeenCalled();
  });
  it.each(["media/not-a-guid", "media/providers/unknown", `media/${id}?q=x`])("keeps %s closed", async (path) => {
    expect((await proxyRequest(makeRequest(path), path.split("?")[0].split("/"))).status).toBe(404);
    expect(fetchMock).not.toHaveBeenCalled();
  });
  it("requires write configuration for POST media", async () => {
    expect((await proxyRequest(makeRequest("media", { method: "POST" }), ["media"])).status).toBe(503);
  });
});

describe("provider proxy boundary", () => {
  it("forwards normalized search to the fixed origin", async () => {
    fetchMock.mockResolvedValue(Response.json({}));
    expect((await proxyRequest(makeRequest("media/external/search?q=++film+%26+music++&provider=tmdb&type=movie&page=2"), ["media", "external", "search"])).status).toBe(200);
    expect(fetchMock.mock.calls[0][0]).toBe("http://api.test:5080/api/v1/media/external/search?q=film+%26+music&provider=tmdb&type=movie&page=2");
  });
  it("canonicalizes preview identity", async () => {
    fetchMock.mockResolvedValue(Response.json({}));
    expect((await proxyRequest(makeRequest("media/external/tmdb/movie/00011"), ["media", "external", "tmdb", "movie", "00011"])).status).toBe(200);
    expect(fetchMock.mock.calls[0][0]).toBe("http://api.test:5080/api/v1/media/external/tmdb/movie/11");
  });
  it.each(["q=a&q=b&type=movie", "q=x&type=movie&url=https://evil.test", "q=%00&type=movie", "q=x&type=movie&page=501"])("rejects invalid external query %s", async query => {
    expect((await proxyRequest(makeRequest(`media/external/search?${query}`), ["media", "external", "search"])).status).toBe(400);
    expect(fetchMock).not.toHaveBeenCalled();
  });
  it.each(["media/providers?q=x", "media/import?q=x", "media/external/tmdb/movie/11?q=x", "media/external/tmdb/album/11", "media/external/unknown/movie/11"])("rejects %s", async path => {
    expect((await proxyRequest(makeRequest(path), path.split("?")[0].split("/"))).status).toBe(404);
    expect(fetchMock).not.toHaveBeenCalled();
  });
  it("requires mutation protections for import", async () => {
    vi.stubEnv("RATEFREAK_WEB_ORIGIN", "http://web.test");
    vi.stubEnv("RATEFREAK_CLIENT_IP_MODE", "loopback");
    vi.stubEnv("RATEFREAK_PROXY_SECRET", "a".repeat(64));
    vi.stubEnv("RATEFREAK_API_URL", "http://localhost:5080");
    expect((await proxyRequest(makeRequest("media/import", { method: "POST", headers: { Origin: "https://evil.test" } }), ["media", "import"])).status).toBe(403);
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

describe("personal-media boundary", () => {
  const id = "a1111111-1111-1111-1111-111111111111";
  it.each(["users/me/library?status=completed&type=movie&page=2&pageSize=20", `media/${id}/reviews?page=2&pageSize=20`])("forwards only approved list query %s", async path => {
    fetchMock.mockResolvedValue(Response.json({}));
    expect((await proxyRequest(makeRequest(path), path.split("?")[0].split("/"))).status).toBe(200);
    expect(fetchMock.mock.calls[0][0]).toBe(`http://api.test:5080/api/v1/${path}`);
  });
  it.each(["users/me/library?status=x", "users/me/library?status=planned&status=completed", `media/${id}/reviews?userId=other`])("rejects invalid list query %s", async path => {
    expect((await proxyRequest(makeRequest(path), path.split("?")[0].split("/"))).status).toBe(400);
    expect(fetchMock).not.toHaveBeenCalled();
  });
  it.each(["PUT", "PATCH", "DELETE"])("requires Origin/JSON/CSRF before %s forwarding", async method => {
    vi.stubEnv("RATEFREAK_API_URL", "http://localhost:5080"); vi.stubEnv("RATEFREAK_WEB_ORIGIN", "http://web.test"); vi.stubEnv("RATEFREAK_CLIENT_IP_MODE", "loopback"); vi.stubEnv("RATEFREAK_PROXY_SECRET", "a".repeat(64));
    const path = method === "PATCH" ? `reviews/${id}` : `media/${id}/rating`;
    const call = (headers: Record<string, string>) => proxyRequest(makeRequest(path, { method, headers }), path.split("/"));
    expect((await call({ Origin: "https://evil.test" })).status).toBe(403);
    expect((await call({ Origin: "http://web.test", "Content-Type": "application/json" })).status).toBe(400);
    expect(fetchMock).not.toHaveBeenCalled();
    fetchMock.mockResolvedValue(Response.json({}));
    expect((await call({ Origin: "http://web.test", "Content-Type": "application/json", "X-CSRF-TOKEN": "csrf" })).status).toBe(200);
    expect(fetchMock.mock.calls[0][1]?.method).toBe(method);
  });
});

describe('follow proxy',()=>{
 const id='a1111111-1111-1111-1111-111111111111';
 it('forwards only bounded canonical paging',async()=>{fetchMock.mockResolvedValue(Response.json({}));const path=`users/${id}/followers`;expect((await proxyRequest(makeRequest(path+'?page=02&pageSize=20'),path.split('/'))).status).toBe(200);expect(fetchMock.mock.calls[0][0]).toBe(`http://api.test:5080/api/v1/${path}?page=2&pageSize=20`);});
 it.each(['page=0','page=10001','page=1&page=2','actor=spoof'])('rejects list query %s locally',async q=>{const path=`users/${id}/following`;expect((await proxyRequest(makeRequest(path+'?'+q),path.split('/'))).status).toBe(400);expect(fetchMock).not.toHaveBeenCalled();});
 it.each(['PUT','DELETE'])('preserves Origin and CSRF guards on %s',async method=>{
  vi.stubEnv('RATEFREAK_API_URL','http://localhost:5080');vi.stubEnv('RATEFREAK_WEB_ORIGIN','http://web.test');vi.stubEnv('RATEFREAK_CLIENT_IP_MODE','loopback');vi.stubEnv('RATEFREAK_PROXY_SECRET','a'.repeat(64));const path=`users/${id}/follow`;
  expect((await proxyRequest(makeRequest(path,{method,body:'{}',headers:{Origin:'https://foreign.test','Content-Type':'application/json','X-CSRF-TOKEN':'token'}}),path.split('/'))).status).toBe(403);
  expect((await proxyRequest(makeRequest(path,{method,body:'{}',headers:{Origin:'http://web.test','Content-Type':'application/json'}}),path.split('/'))).status).toBe(400);expect(fetchMock).not.toHaveBeenCalled();
 });
});

describe('review comment proxy',()=>{
 const id='a1111111-1111-1111-1111-111111111111';
 it('forwards exact public discussion and canonical comment paging',async()=>{fetchMock.mockImplementation(async()=>Response.json({}));const path=`reviews/${id}/comments`;expect((await proxyRequest(makeRequest(path+'?page=02&pageSize=20'),path.split('/'))).status).toBe(200);expect(fetchMock.mock.calls[0][0]).toBe(`http://api.test:5080/api/v1/${path}?page=2&pageSize=20`);expect((await proxyRequest(makeRequest(`reviews/${id}`),['reviews',id])).status).toBe(200);});
 it.each(['page=0','page=10001','page=1&page=2','author=spoof'])('rejects invalid comment query %s locally',async q=>{const path=`reviews/${id}/comments`;expect((await proxyRequest(makeRequest(path+'?'+q),path.split('/'))).status).toBe(400);expect(fetchMock).not.toHaveBeenCalled();});
 it.each(['POST','PATCH','DELETE'])('guards comment %s writes',async method=>{vi.stubEnv('RATEFREAK_API_URL','http://localhost:5080');vi.stubEnv('RATEFREAK_WEB_ORIGIN','http://web.test');vi.stubEnv('RATEFREAK_CLIENT_IP_MODE','loopback');vi.stubEnv('RATEFREAK_PROXY_SECRET','a'.repeat(64));const path=method==='POST'?`reviews/${id}/comments`:`comments/${id}`;
 expect((await proxyRequest(makeRequest(path,{method,body:'{}',headers:{Origin:'https://foreign.test','Content-Type':'application/json','X-CSRF-TOKEN':'token'}}),path.split('/'))).status).toBe(403);
 expect((await proxyRequest(makeRequest(path,{method,body:'{}',headers:{Origin:'http://web.test','Content-Type':'application/json'}}),path.split('/'))).status).toBe(400);expect(fetchMock).not.toHaveBeenCalled();});
});

it.each(['reviews','comments'])('guards and relays real reporting route %s',async segment=>{
 vi.stubEnv('RATEFREAK_WEB_ORIGIN','http://web.test');vi.stubEnv('RATEFREAK_API_URL','http://localhost:5080');vi.stubEnv('RATEFREAK_CLIENT_IP_MODE','loopback');vi.stubEnv('RATEFREAK_PROXY_SECRET','a'.repeat(64));
 const path=[segment,'a1111111-1111-1111-1111-111111111111','reports'];
 for(const origin of [undefined,'https://evil.test']){
  const headers:Record<string,string>={'Content-Type':'application/json'};if(origin)headers.Origin=origin;
  expect((await proxyRequest(makeRequest(path.join('/'),{method:'POST',headers,body:'{"reason":"spam"}'}),path)).status).toBe(403);
 }
 expect(fetchMock).not.toHaveBeenCalled();
 fetchMock.mockResolvedValue(Response.json({id:'report',status:'open'},{status:201,headers:{'Retry-After':'60'}}));
 const response=await proxyRequest(makeRequest(path.join('/'),{method:'POST',headers:{Origin:'http://web.test','Content-Type':'application/json','X-CSRF-TOKEN':'csrf',Cookie:'ratefreak.session=s; ratefreak.csrf=c'},body:'{"reason":"spam"}'}),path);
 expect(response.status).toBe(201);expect(response.headers.get('cache-control')).toBe('no-store');expect(response.headers.get('retry-after')).toBe('60');expect(new Headers(fetchMock.mock.calls[0][1]?.headers).get('X-CSRF-TOKEN')).toBe('csrf');
});
it.each([['reports','resolve'],['reviews','visibility'],['comments','visibility']])('retains staff write guards for %s',async(segment,action)=>{
 vi.stubEnv('RATEFREAK_API_URL','http://localhost:5080');vi.stubEnv('RATEFREAK_WEB_ORIGIN','http://web.test');vi.stubEnv('RATEFREAK_CLIENT_IP_MODE','loopback');vi.stubEnv('RATEFREAK_PROXY_SECRET','a'.repeat(64));
 const path=['moderation',segment,'a1111111-1111-1111-1111-111111111111',action];
 expect((await proxyRequest(makeRequest(path.join('/'),{method:'POST',headers:{Origin:'https://evil.test','Content-Type':'application/json'},body:'{}'}),path)).status).toBe(403);expect(fetchMock).not.toHaveBeenCalled();
 fetchMock.mockResolvedValue(new Response(null,{status:204}));const response=await proxyRequest(makeRequest(path.join('/'),{method:'POST',headers:{Origin:'http://web.test','Content-Type':'application/json','X-CSRF-TOKEN':'token'},body:'{}'}),path);expect(response.status).toBe(204);expect(response.headers.get('Cache-Control')).toBe('no-store');expect(new Headers(fetchMock.mock.calls[0][1]?.headers).get('X-CSRF-TOKEN')).toBe('token');
});
it('forwards only validated staff list query fields',async()=>{const path=['moderation','reports'];fetchMock.mockResolvedValue(Response.json({items:[]}));const response=await proxyRequest(makeRequest('moderation/reports?status=resolved&page=2&pageSize=20'),path);expect(response.status).toBe(200);expect(String(fetchMock.mock.calls[0][0])).toBe('http://api.test:5080/api/v1/moderation/reports?status=resolved&page=2&pageSize=20');fetchMock.mockClear();expect((await proxyRequest(makeRequest('moderation/reports?status=open&status=resolved'),path)).status).toBe(400);expect(fetchMock).not.toHaveBeenCalled();});

describe("account recovery boundary", () => {
  beforeEach(() => {
    vi.stubEnv("RATEFREAK_API_URL", "http://localhost:5080");
    vi.stubEnv("RATEFREAK_WEB_ORIGIN", "http://web.test");
    vi.stubEnv("RATEFREAK_CLIENT_IP_MODE", "loopback");
    vi.stubEnv("RATEFREAK_PROXY_SECRET", "a".repeat(64));
  });
  it.each(["recovery-code", "reset-password"])("forwards %s only through the protected mutation boundary", async (route) => {
    fetchMock.mockResolvedValue(Response.json({ recoveryCode: "secret-code" }));
    const path = `auth/${route}`;
    const request = { method: "POST", headers: { Origin: "http://web.test", "Content-Type": "application/json", "X-CSRF-TOKEN": "token" }, body: JSON.stringify({ password: "new-password", recoveryCode: "saved-code" }) };
    const response = await proxyRequest(makeRequest(path, request), path.split("/"));
    expect(response.status).toBe(200);
    expect(response.headers.get("cache-control")).toBe("no-store");
    expect(await response.json()).toEqual({ recoveryCode: "secret-code" });
    const options = fetchMock.mock.calls[0][1];
    expect(new TextDecoder().decode(options?.body as Uint8Array)).toBe(request.body);
    expect(new Headers(options?.headers).get("X-CSRF-TOKEN")).toBe("token");
    fetchMock.mockClear();
    const denied = await proxyRequest(makeRequest(path, { ...request, headers: { ...request.headers, Origin: "https://evil.test" } }), path.split("/"));
    expect(denied.status).toBe(403);
    expect(fetchMock).not.toHaveBeenCalled();
    expect((await proxyRequest(makeRequest(path), path.split("/"))).status).toBe(405);
    expect((await proxyRequest(makeRequest(`${path}?code=secret`, request), path.split("/"))).status).toBe(404);
  });
  it("allows enrollment status reads without allowing writes", async () => {
    fetchMock.mockResolvedValue(Response.json({ hasPassword: true, hasRecoveryCode: false }));
    const response = await proxyRequest(makeRequest("auth/recovery-status"), ["auth", "recovery-status"]);
    expect(response.status).toBe(200);
    expect(response.headers.get("cache-control")).toBe("no-store");
    expect((await proxyRequest(makeRequest("auth/recovery-status", { method: "POST" }), ["auth", "recovery-status"])).status).toBe(405);
  });
});

it("proxies authenticated feed filters and cursor without caching", async () => {
  fetchMock.mockResolvedValue(Response.json({items:[],nextCursor:null,hasFollowees:false}));
  const response = await proxyRequest(makeRequest("feed?tab=community&type=book&cursor=abc_123", {headers:{Cookie:"ratefreak.session=s"}}), ["feed"]);
  expect(response.status).toBe(200);
  expect(response.headers.get("cache-control")).toBe("no-store");
  expect(String(fetchMock.mock.calls[0][0])).toBe("http://api.test:5080/api/v1/feed?tab=community&type=book&cursor=abc_123");
});

it.each(["tab=popular", "type=film", "tab=following&tab=community", "unknown=1", "cursor="+"x".repeat(1025)])("rejects invalid feed query %s",async query=>{
  const response=await proxyRequest(makeRequest("feed?"+query),["feed"]);
  expect(response.status).toBe(400);expect(fetchMock).not.toHaveBeenCalled();
});

it('proxies only the current account recent ratings without accepting user/query overrides', async () => {
  fetchMock.mockResolvedValue(Response.json({items:[]}));
  const path=['users','me','ratings','recent'];
  const response=await proxyRequest(makeRequest(path.join('/'),{headers:{Cookie:'ratefreak.session=owner'}}),path);
  expect(response.status).toBe(200);expect(response.headers.get('cache-control')).toBe('no-store');
  expect(String(fetchMock.mock.calls[0][0])).toBe('http://api.test:5080/api/v1/users/me/ratings/recent');
  fetchMock.mockClear();
  expect((await proxyRequest(makeRequest(path.join('/')+'?userId=other'),path)).status).toBe(404);
  expect((await proxyRequest(makeRequest(path.join('/'),{method:'POST'}),path)).status).toBe(405);
  expect(fetchMock).not.toHaveBeenCalled();
});
