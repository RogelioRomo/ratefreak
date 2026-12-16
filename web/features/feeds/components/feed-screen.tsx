'use client';
import Link from 'next/link';
import { useEffect, useId, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { useQueries, useQueryClient } from '@tanstack/react-query';
import { Select } from '@/components/ui/select';
import { Button } from '@/components/ui/button';
import { RefreshStatus } from '@/components/ui/refresh-status';
import { LoadingState } from '@/components/ui/loading-state';
import { ReadErrorState } from "@/components/ui/read-error-state";
import { useSession } from '@/features/auth/hooks/use-session';
import { ApiError } from '@/shared/api/api-error';
import { useFeed } from '../hooks/use-feed';
import { getFeed } from '../api/feed';
import { feedKeys, resetFeeds } from '../query/keys';
import { readFeedFilters, feedHref } from '../query/filters';
import type { FeedFilters } from '../interfaces/feed';
import { pageRefreshEvent } from '@/features/pwa/events/page-refresh';
import { RecentlyRated } from '@/features/home/components/recently-rated';
import { FeedEntryCard } from './feed-entry';
import styles from './feed.module.css';
export function FeedScreen({accountId}:{accountId:string}) {
  const search=useSearchParams();const filters=readFeedFilters(new URLSearchParams(search.toString()));
  if(!filters)return <section className={styles.screen}><h1>Your feed</h1><p role="alert">Invalid feed filters.</p><Link href="/">Reset feed</Link></section>;
  return <FeedView key={`${accountId}:${filters.tab}:${filters.type}`} accountId={accountId} filters={filters}/>;
}
function FeedView({accountId,filters}:{accountId:string;filters:FeedFilters}) {
  const mediaTypeId=useId();
  const router=useRouter();const client=useQueryClient();const session=useSession();
  const [navigation,setNavigation]=useState<{cursor:string|null;prior:(string|null)[];target?:string}>({cursor:filters.cursor,prior:[]});
  if(navigation.cursor!==filters.cursor)setNavigation({cursor:filters.cursor,prior:navigation.target===filters.cursor?[...navigation.prior,navigation.cursor]:[]});
  const current=useFeed(accountId,filters,true);
  const previous=useQueries({queries:navigation.prior.map(cursor=>({queryKey:feedKeys.page(accountId,filters.tab,filters.type,cursor),queryFn:({signal}:{signal:AbortSignal})=>getFeed({...filters,cursor},signal),staleTime:30_000,retry:false,refetchOnWindowFocus:'always' as const}))});
  const queries=[...previous,current];const error=queries.find(query=>query.isError)?.error;
  const unauthorized=queries.some(query=>query.error instanceof ApiError && query.error.status===401);
  const {refresh:refreshSession}=session;
  useEffect(()=>{if(unauthorized)void refreshSession().catch(()=>{});},[unauthorized,refreshSession]);
  const loading=queries.some(query=>query.isPending);
  const entries=[...new Map(queries.flatMap(query=>query.data?.items??[]).map(entry=>[`${entry.author.id}:${entry.media.id}`,entry])).values()].sort((a,b)=>timeKey(b.publishedAt).localeCompare(timeKey(a.publishedAt)) || a.author.id.localeCompare(b.author.id) || a.media.id.localeCompare(b.media.id));
  const refresh=()=>{setNavigation({cursor:null,prior:[]});if(filters.cursor)router.push(feedHref({...filters,cursor:null}));void resetFeeds(client);};
  useEffect(() => {
    const reset = () => {
      setNavigation({cursor:null,prior:[]});
      if (filters.cursor) router.replace(feedHref({...filters,cursor:null}));
    };
    window.addEventListener(pageRefreshEvent, reset);
    return () => window.removeEventListener(pageRefreshEvent, reset);
  }, [filters, router]);
  return <section className={styles.screen} aria-label="Your feed">
    <RecentlyRated key={accountId} accountId={accountId} />
    <div className={styles.toolbar}><nav className={styles.tabs} aria-label="Feed"><Link scroll={false} href={feedHref({...filters,tab:'following',cursor:null})} aria-current={filters.tab==='following'?'page':undefined}>Following</Link><Link scroll={false} href={feedHref({...filters,tab:'community',cursor:null})} aria-current={filters.tab==='community'?'page':undefined}>Community</Link></nav>
      <div className={styles.filters}><div className={styles.typeFilter}><label htmlFor={mediaTypeId}>Media type</label><Select id={mediaTypeId} value={filters.type} onChange={event=>router.push(feedHref({...filters,type:event.target.value as FeedFilters['type'],cursor:null}))}><option value="">All media</option><option value="movie">Movies</option><option value="tv_show">Television</option><option value="album">Albums</option><option value="song">Songs</option><option value="video_game">Games</option><option value="book">Books</option><option value="custom">Custom</option></Select></div><Button className={styles.refreshButton} variant="secondary" disabled={queries.some(query=>query.isFetching)} onClick={refresh}>Refresh</Button></div>
    </div>
    <p className={styles.context}>{filters.tab==='following'?'Public opinions from people you follow.':'Public opinions from across this instance.'}</p>
    <RefreshStatus active={!loading && !error && !!entries.length && queries.some(query=>query.isFetching)} label="Refreshing feed…" />{error ? <ReadErrorState error={error} returnTo="/" title="Feed unavailable." description="We couldn’t refresh this feed. Please try again." onRetry={()=>{void resetFeeds(client);}}/> : loading && !entries.length ? <LoadingState layout="feed" label="Loading feed…"/> : entries.length ? <><ul className={styles.list} aria-busy={queries.some(query=>query.isFetching)}>{entries.map(entry=><li key={`${entry.author.id}:${entry.media.id}`}><FeedEntryCard entry={entry}/></li>)}</ul><div className={styles.pagination}>{loading ? <p role="status">Loading more…</p> : current.data?.nextCursor ? <Button variant="secondary" onClick={()=>{const next=current.data!.nextCursor!;setNavigation({...navigation,target:next});router.push(feedHref({...filters,cursor:next}), { scroll: false });}}>Load more</Button> : <p>You’re all caught up.</p>}</div></> : <div className={styles.empty}><h2>{filters.tab==='following'&&!current.data?.hasFollowees?'Find your people.':'No activity here yet.'}</h2><p>{filters.tab==='following'?'Follow reviewers whose taste interests you. Their public reviews and shared ratings will appear here.':filters.type?'Try another media type, or share an opinion of your own.':'Be the first to write a review or share a rating.'}</p>{filters.tab==='following'?<Link scroll={false} href={feedHref({tab:'community',type:'',cursor:null})}>Explore Community</Link>:<Link href="/catalog">Browse the catalog</Link>}</div>}
  </section>;
}

// The API returns UTC times; pad fractional precision so microsecond ties retain server ordering.
function timeKey(value: string): string { const [whole, fraction = ''] = value.replace(/Z$|\+00:00$/, '').split('.'); return whole + '.' + fraction.padEnd(7, '0'); }
