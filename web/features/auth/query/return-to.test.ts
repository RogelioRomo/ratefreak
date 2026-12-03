import { expect, it } from "vitest";
import { safePreviewReturnTo } from "./return-to";
it('accepts only canonical internal preview paths',()=>expect(safePreviewReturnTo('/catalog/discover/tmdb/movie/11')).toBe('/catalog/discover/tmdb/movie/11'));
it.each([null,'https://evil.test','//evil.test','/account','/catalog/discover/tmdb/movie/0011','/catalog/discover/tmdb/movie/11?x=y','/catalog/discover/tmdb/album/11','/%63atalog/discover/tmdb/movie/11','/catalog/discover/tmdb/movie/11#x'])('rejects continuation %s',x=>expect(safePreviewReturnTo(x)).toBeNull());
it.each(['/library','/catalog/a1111111-1111-1111-1111-111111111111'])('accepts approved personal continuation %s',x=>expect(safePreviewReturnTo(x)).toBe(x));
it.each(['/library?status=unknown','/catalog/not-guid','/catalog/A1111111-1111-1111-1111-111111111111','/library#x'])('rejects ambiguous personal continuation %s',x=>expect(safePreviewReturnTo(x)).toBeNull());
it.each(['/collections','/collections/new','/collections/a1111111-1111-1111-1111-111111111111'])('accepts canonical collection continuation %s',x=>expect(safePreviewReturnTo(x)).toBe(x));
it.each(['/collections?scope=mine','/collections/new#x','/collections/A1111111-1111-1111-1111-111111111111','/collections/not-guid','/%63ollections','//collections','/collections/new/'])('rejects ambiguous collection continuation %s',x=>expect(safePreviewReturnTo(x)).toBeNull());
it('allows profile continuation without accepting redirects or queries',()=>{
 expect(safePreviewReturnTo('/users/Test_user')).toBe('/users/Test_user');
 for(const path of ['/users/ab','/users/user?next=evil','/users/user/extra','//users/user','/users/user#x','/users/%75ser'])expect(safePreviewReturnTo(path)).toBeNull();
});

it('allows only canonical review-discussion continuations',()=>{const id='a1111111-1111-1111-1111-111111111111';expect(safePreviewReturnTo('/reviews/'+id)).toBe('/reviews/'+id);for(const path of ['/reviews/'+id+'#comment','/reviews/'+id.toUpperCase(),'/reviews/not-guid','//reviews/'+id])expect(safePreviewReturnTo(path)).toBeNull();});

it('accepts only canonical public report pagination continuations',()=>{const id='a1111111-1111-1111-1111-111111111111';for(const [segment,key] of [['reviews','page'],['catalog','reviewsPage']]){const base=`/${segment}/${id}`;expect(safePreviewReturnTo(`${base}?${key}=2`)).toBe(`${base}?${key}=2`);for(const suffix of [`?${key}=0`,`?${key}=01`,`?${key}=10001`,`?${key}=2&x=y`,`?${key}=2#x`,`?${key}=2&${key}=3`])expect(safePreviewReturnTo(base+suffix)).toBeNull();}});

it.each(['/library/history','/library/history?year=2025&month=2&page=2'])('accepts canonical private history continuation %s',value=>expect(safePreviewReturnTo(value)).toBe(value));
it.each(['/library/history?month=2','/library/history?year=0','/library/history?year=2025&year=2024','/library/history?year=2025#x','/library/history/extra','//library/history'])('rejects invalid history continuation %s',value=>expect(safePreviewReturnTo(value)).toBeNull());

it.each(['/catalog/discover','/catalog/discover?q=film&provider=tmdb&type=movie&page=2','/catalog/discover?q=album&provider=musicbrainz&type=album&page=1&artwork=all'])('accepts safe discovery search continuation %s',value=>expect(safePreviewReturnTo(value)).toBe(value));
it.each(['/catalog/discover?next=https://evil.test','/catalog/discover?q=a&q=b','/catalog/discover?q=film#x','/catalog/discover?provider=unknown','/catalog/discover?type=episode','/catalog/discover?page=501','//catalog/discover'])('rejects unsafe discovery continuation %s',value=>expect(safePreviewReturnTo(value)).toBeNull());

it("preserves validated browsing context through login without accepting nested redirects", () => {
 const base = "/catalog/discover/tmdb/movie/11";
 const valid = `${base}?${new URLSearchParams({ returnTo: "/catalog/discover?q=film&provider=tmdb&type=movie&page=2" })}`;
 expect(safePreviewReturnTo(valid)).toBe(valid);
 expect(safePreviewReturnTo("/library?status=planned&page=2")).toBe("/library?status=planned&page=2");
 for (const destination of ["https://evil.test", "/catalog/discover/tmdb/movie/11", "/catalog?returnTo=%2Flibrary"]) {
   expect(safePreviewReturnTo(`${base}?${new URLSearchParams({returnTo: destination})}`)).toBeNull();
 }
});

it("preserves a title's review page and safe list destination through sign-in", () => {
 const base="/catalog/a1111111-1111-1111-1111-111111111111";
 const query=new URLSearchParams({returnTo:"/library?status=planned&page=2",reviewsPage:"2"});
 expect(safePreviewReturnTo(`${base}?${query}`)).toBe(`${base}?${query}`);
 for (const suffix of ["&reviewsPage=2&reviewsPage=3", "&reviewsPage=0", "&other=2"]) expect(safePreviewReturnTo(`${base}?returnTo=%2Flibrary${suffix}`)).toBeNull();
});
