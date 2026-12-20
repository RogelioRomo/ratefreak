// @vitest-environment jsdom
import { selectValue } from "@/test/select-value";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, expect, it, vi } from "vitest";
import type { SessionContextValue } from "@/features/auth/interfaces/session-context-value";
import { SessionContext } from "@/features/auth/session/session-context";
import { DiscoveryScreen } from "./discovery-screen";
import { ProviderPreviewScreen } from "./provider-preview-screen";
const route=vi.hoisted(()=>({query:'',push:vi.fn()}));
vi.mock('next/navigation',()=>({useSearchParams:()=>new URLSearchParams(route.query),useRouter:()=>({push:route.push})}));
const caps=[{name:'tmdb',enabled:true,supportedTypes:['movie','tv_show'],attribution:'This product uses the TMDB API but is not endorsed or certified by TMDB.',attributionUrl:'https://evil.test'},{name:'musicbrainz',enabled:true,supportedTypes:['album'],attribution:'MusicBrainz metadata',attributionUrl:'https://musicbrainz.org'},{name:'igdb',enabled:false,supportedTypes:['video_game'],attribution:'IGDB',attributionUrl:'https://www.igdb.com'}];
const item={provider:'tmdb',externalId:'11',type:'movie',title:'A Film',description:null,releaseDate:null,imageReference:null,metadata:{}};
const account={id:"reader",handle:"reader",displayName:"Reader",email:"reader@example.test",createdAt:"2026-01-01"};
let session:SessionContextValue={account,isLoading:false,isTransitioning:false,error:null,refresh:vi.fn(),runExclusive:vi.fn(),changeIdentity:vi.fn()};
const fetchMock=vi.fn<typeof fetch>();
function setup(child=<DiscoveryScreen/>){const client=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0}}});return render(child,{wrapper:({children})=><QueryClientProvider client={client}><SessionContext.Provider value={session}>{children}</SessionContext.Provider></QueryClientProvider>});}
beforeEach(()=>{session={account,isLoading:false,isTransitioning:false,error:null,refresh:vi.fn(async()=>{}),runExclusive:async fn=>fn(),changeIdentity:vi.fn()};route.query='';route.push.mockReset();fetchMock.mockReset();vi.stubGlobal('fetch',fetchMock);fetchMock.mockImplementation(async url=>String(url).endsWith('/providers')?Response.json(caps):String(url).includes('/external/search')?Response.json({provider:'tmdb',page:1,totalPages:3,items:[item]}):Response.json(item));});
it('shows initial guidance and capabilities without external search',async()=>{
 setup();expect(await screen.findByText('Search a provider to find your next title.')).toBeInTheDocument();
 expect(fetchMock.mock.calls.every(([url])=>String(url).endsWith('/providers'))).toBe(true);
 fireEvent.keyDown(screen.getByLabelText('Provider'), {key:'Enter'});
 expect(screen.getByRole('option',{name:'IGDB (unavailable)'})).toHaveAttribute('aria-disabled','true');
});
it('submits normalized filters, resets page and adapts draft types',async()=>{
 route.query='q=old&provider=tmdb&type=movie&page=2';setup();await screen.findByText('A Film');
 selectValue(screen.getByLabelText('Provider'), 'musicbrainz');
 expect(screen.getByLabelText('Media type')).toHaveTextContent('Albums');
 fireEvent.change(screen.getByLabelText('Title'),{target:{value:'  A & B  '}});
 fireEvent.click(screen.getByRole('button',{name:'Search providers'}));
 expect(route.push).toHaveBeenCalledWith('/catalog/discover?q=A+%26+B&provider=musicbrainz&type=album&page=1');
});
it('submits separate MusicBrainz artist and title fields and resets the page',async()=>{
 route.query='q=Time&artist=Pink+Floyd&provider=musicbrainz&type=album&page=2';setup();
 const artist=await screen.findByLabelText('Artist');
 expect(artist).toHaveValue('Pink Floyd');expect(screen.getByLabelText('Title')).toHaveValue('Time');
 fireEvent.change(artist,{target:{value:'  David Bowie  '}});
 fireEvent.click(screen.getByRole('button',{name:'Search providers'}));
 expect(route.push).toHaveBeenCalledWith('/catalog/discover?q=Time&provider=musicbrainz&type=album&page=1&artist=David+Bowie');
});
it('allows MusicBrainz artist-only searches and keeps other provider searches title-only',async()=>{
 route.query='provider=musicbrainz&type=album';setup();
 const artist=await screen.findByLabelText('Artist');
 expect(screen.getByLabelText('Title')).toBeRequired();
 fireEvent.change(artist,{target:{value:'Pink Floyd'}});
 expect(screen.getByLabelText('Title')).not.toBeRequired();
 fireEvent.click(screen.getByRole('button',{name:'Search providers'}));
 expect(route.push).toHaveBeenCalledWith('/catalog/discover?q=&provider=musicbrainz&type=album&page=1&artist=Pink+Floyd');
 selectValue(screen.getByLabelText('Provider'),'tmdb');
 expect(screen.queryByLabelText('Artist')).not.toBeInTheDocument();expect(screen.getByLabelText('Title')).toBeRequired();
 fireEvent.change(screen.getByLabelText('Title'),{target:{value:'Time'}});
 fireEvent.click(screen.getByRole('button',{name:'Search providers'}));
 expect(route.push).toHaveBeenLastCalledWith('/catalog/discover?q=Time&provider=tmdb&type=movie&page=1');
});
it.each([
 ['urn:ratefreak:provider-busy','Search is busy.','Another music request is finishing.'],
 ['urn:ratefreak:provider-rate-limited','Provider is busy.','The provider asked us to wait'],
])('distinguishes the %s failure from an upstream outage',async(type,title,description)=>{
 route.query='q=Time&provider=musicbrainz&type=album';
 fetchMock.mockImplementation(async url=>String(url).endsWith('/providers')?Response.json(caps):Response.json({type},{status:503,headers:{'Retry-After':'1'}}));
 setup();const alert=await screen.findByRole('alert');
 expect(alert).toHaveTextContent(title);expect(alert).toHaveTextContent(description);
 expect(alert).not.toHaveTextContent('Provider unavailable.');
});
it('restores URL filters and isolates late responses',async()=>{
 let resolve!:(r:Response)=>void;
 fetchMock.mockImplementation(url=>String(url).endsWith('/providers')?Promise.resolve(Response.json(caps)):String(url).includes('q=old')?new Promise(r=>{resolve=r;}):Promise.resolve(Response.json({provider:'tmdb',page:1,totalPages:3,items:[{...item,title:'New result'}]})));
 route.query='q=old&provider=tmdb&type=movie&page=2';const view=setup();await screen.findByLabelText('Title');
 route.query='q=new&provider=tmdb&type=tv_show&page=1';view.rerender(<DiscoveryScreen/>);
 expect(await screen.findByDisplayValue('new')).toBeInTheDocument();expect(await screen.findByText('New result')).toBeInTheDocument();
 await act(async()=>resolve(Response.json({provider:'tmdb',page:2,totalPages:3,items:[item]})));expect(screen.queryByText('A Film')).not.toBeInTheDocument();
});
it('links results to previews and uses provider page totals',async()=>{route.query='q=film';setup();expect(await screen.findByRole('link',{name:'A Film'})).toHaveAttribute('href','/catalog/discover/tmdb/movie/11?returnTo=%2Fcatalog%2Fdiscover%3Fq%3Dfilm%26provider%3Dtmdb%26type%3Dmovie%26page%3D1');expect(screen.getByText('1 result on this page')).toBeInTheDocument();expect(screen.getByRole('link',{name:/next/i})).toHaveAttribute('href','/catalog/discover?q=film&provider=tmdb&type=movie&page=2');expect(screen.getByRole('link',{name:'TMDB attribution'})).toHaveAttribute('href','https://www.themoviedb.org');});
it.each(['q=x&q=y','q=x&provider=igdb&type=video_game'])('rejects invalid/disabled URL %s without external request',async q=>{route.query=q;setup();await screen.findByRole('alert');expect(fetchMock.mock.calls.every(([url])=>String(url).endsWith('/providers'))).toBe(true);});
it('shows no providers and retryable capability failures',async()=>{fetchMock.mockResolvedValue(Response.json(caps.map(x=>({...x,enabled:false}))));setup();expect(await screen.findByRole('alert')).toHaveTextContent('No metadata providers');});
it('recovers from an empty later page',async()=>{route.query='q=empty&provider=tmdb&type=movie&page=3';fetchMock.mockImplementation(async url=>String(url).endsWith('/providers')?Response.json(caps):Response.json({provider:'tmdb',page:3,totalPages:3,items:[]}));setup();expect(await screen.findByText('No titles on this page.')).toBeInTheDocument();expect(screen.getByRole('link',{name:'Go to first page'})).toHaveAttribute('href','/catalog/discover?q=empty&provider=tmdb&type=movie&page=1');});
it('previews honest fields and offers authenticated import',async()=>{setup(<ProviderPreviewScreen provider="tmdb" type="movie" externalId="11"/>);expect(await screen.findByRole('heading',{level:1,name:'A Film'})).toBeInTheDocument();expect(screen.getByText('No description available yet.')).toBeInTheDocument();expect(screen.getByRole('button',{name:'Import to catalog'})).toBeVisible();});
it.each([404,429,503])('shows preview %s honestly',async status=>{fetchMock.mockImplementation(async url=>String(url).endsWith('/providers')?Response.json(caps):Response.json({}, {status}));setup(<ProviderPreviewScreen provider="tmdb" type="movie" externalId="11"/>);if(status===404){expect(await screen.findByRole('heading',{name:'Title not found.'})).toBeVisible();expect(screen.queryByRole('button',{name:'Retry'})).toBeNull();}else expect(await screen.findByRole('alert')).toHaveTextContent(status===429?'Too many requests':'Provider unavailable');expect(screen.getByRole('heading',{level:1,name:'Provider preview.'})).toBeInTheDocument();});

it('renders a direct Open Library cover and source attribution on the preview', async()=>{
 const imageReference='https://covers.openlibrary.org/b/id/12345-L.jpg?default=false';
 const book={...item,provider:'openlibrary',externalId:'OL123W',type:'book',title:'A Book',imageReference};
 fetchMock.mockImplementation(async url=>String(url).endsWith('/providers')?Response.json([...caps,{name:'openlibrary',enabled:true,supportedTypes:['book'],attribution:'Open Library metadata',attributionUrl:'https://openlibrary.org'}]):Response.json(book));
 setup(<ProviderPreviewScreen provider="openlibrary" type="book" externalId="OL123W"/>);
 const image=await screen.findByRole('img',{name:'Artwork for A Book'});
 expect(image).toHaveAttribute('src',imageReference);expect(image).not.toHaveAttribute('srcset');
 expect(screen.getByRole('link',{name:'Open Library attribution'})).toHaveAttribute('href','https://openlibrary.org');
});

it('requires login before anonymous discovery fetches any provider data',()=>{
 session={...session,account:null};route.query='q=film&provider=tmdb&type=movie&page=2';setup();
 expect(screen.queryByRole('searchbox')).toBeNull();expect(fetchMock).not.toHaveBeenCalled();
 expect(screen.getByRole('link',{name:'Log in to discover titles'})).toHaveAttribute('href','/login?returnTo=%2Fcatalog%2Fdiscover%3Fq%3Dfilm%26provider%3Dtmdb%26type%3Dmovie%26page%3D2');
});
it.each(['loading','transition','error'])('does not start discovery while the session is %s',state=>{
 session={...session,account:state==='loading'?undefined:account,isLoading:state==='loading',isTransitioning:state==='transition',error:state==='error'?new Error('session offline'):null};
 route.query='q=film';setup();expect(fetchMock).not.toHaveBeenCalled();expect(screen.queryByRole('searchbox')).toBeNull();
});
it('blocks anonymous direct previews before any provider request',()=>{
 session={...session,account:null};setup(<ProviderPreviewScreen provider="tmdb" type="movie" externalId="11"/>);
 expect(fetchMock).not.toHaveBeenCalled();
 expect(screen.getByRole('link',{name:'Log in to discover titles'})).toHaveAttribute('href','/login?returnTo=%2Fcatalog%2Fdiscover%2Ftmdb%2Fmovie%2F11');
});
it('conceals loaded provider results and cancels a pending search on logout',async()=>{
 route.query='q=film';const view=setup();await screen.findByRole('link',{name:'A Film'});
 let signal:AbortSignal|undefined|null;
 fetchMock.mockImplementation((_url,options)=>{signal=options?.signal;return new Promise(()=>{});});
 route.query='q=other';view.rerender(<DiscoveryScreen/>);
 await waitFor(()=>expect(signal).toBeDefined());
 session={...session,account:null};view.rerender(<DiscoveryScreen/>);
 expect(screen.queryByRole('searchbox')).toBeNull();expect(screen.queryByRole('link',{name:'A Film'})).toBeNull();expect(signal?.aborted).toBe(true);
});

it('isolates provider results when the signed-in account changes',async()=>{
 route.query='q=film';const view=setup();await screen.findByRole('link',{name:'A Film'});
 fetchMock.mockImplementation(()=>new Promise(()=>{}));
 session={...session,account:{...account,id:'other'}};view.rerender(<DiscoveryScreen/>);
 expect(screen.queryByRole('link',{name:'A Film'})).toBeNull();
 expect(screen.getByRole('status')).toHaveTextContent('Searching provider…');
});

it('returns from a provider preview to the submitted search', async () => {
 route.query = new URLSearchParams({returnTo:'/catalog/discover?q=film&provider=tmdb&type=movie&page=2'}).toString();
 setup(<ProviderPreviewScreen provider="tmdb" type="movie" externalId="11"/>);
 expect(await screen.findByRole('link',{name:'Back to discovery'})).toHaveAttribute('href','/catalog/discover?q=film&provider=tmdb&type=movie&page=2');
});
