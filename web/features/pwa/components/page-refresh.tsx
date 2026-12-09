'use client';
import { useContext, useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';
import { IconLoader2 } from '@tabler/icons-react';
import { PwaContext } from './pwa-context';
import { pageRefreshEvent } from '../events/page-refresh';
import styles from './page-refresh.module.css';

export function PageRefresh() {
  const pwa = useContext(PwaContext), client = useQueryClient(), router = useRouter();
  const [distance, setDistance] = useState(0), [refreshing, setRefreshing] = useState(false);
  const busy = useRef(false);
  async function refresh() {
    if (busy.current) return;
    busy.current = true; setRefreshing(true);
    try { window.dispatchEvent(new Event(pageRefreshEvent)); router.refresh(); await client.invalidateQueries(); }
    finally { busy.current = false; setRefreshing(false); }
  }
  const refreshRef = useRef(refresh);
  useEffect(() => { refreshRef.current = refresh; });
  useEffect(() => {
    if (!pwa?.installed) return;
    let origin: { x: number; y: number } | null = null, pull = 0;
    function reset() { origin = null; pull = 0; setDistance(0); }
    function start(event: TouchEvent) {
      reset();
      if (busy.current || window.scrollY > 0 || event.touches.length !== 1) return;
      const target = event.target;
      if (target instanceof Element && target.closest('input, textarea, select, button, a, [contenteditable], [role="slider"], [role="dialog"]')) return;
      for (let node = target instanceof Element ? target : null; node && node !== document.body; node = node.parentElement) {
        if (node.scrollHeight > node.clientHeight && /auto|scroll/.test(getComputedStyle(node).overflowY)) return;
      }
      origin = { x: event.touches[0].clientX, y: event.touches[0].clientY };
    }
    function move(event: TouchEvent) {
      if (!origin) return;
      if (event.touches.length !== 1 || window.scrollY > 0) { reset(); return; }
      const dx = event.touches[0].clientX - origin.x, dy = event.touches[0].clientY - origin.y;
      if (dy <= 0 || Math.abs(dx) > dy) { reset(); return; }
      if (event.cancelable) event.preventDefault();
      pull = Math.min(100, dy * .5); setDistance(pull);
    }
    function end() { const ready = pull >= 72; reset(); if (ready) void refreshRef.current(); }
    document.addEventListener('touchstart', start, { passive: true });
    document.addEventListener('touchmove', move, { passive: false });
    document.addEventListener('touchend', end); document.addEventListener('touchcancel', reset);
    return () => {
      document.removeEventListener('touchstart', start); document.removeEventListener('touchmove', move);
      document.removeEventListener('touchend', end); document.removeEventListener('touchcancel', reset);
    };
  }, [pwa?.installed]);
  if (!pwa?.installed || (!refreshing && distance === 0)) return null;
  return <div className={styles.control} style={{ transform: `translateY(${refreshing ? 48 : Math.min(distance * .65, 64)}px)`, opacity: refreshing ? 1 : Math.min(distance / 36, 1) }} role="status">
    <span className={styles.srOnly}>{refreshing ? 'Refreshing…' : distance >= 72 ? 'Release to refresh' : 'Pull down to refresh'}</span>
    <span className={`${styles.indicator} ${refreshing ? styles.refreshing : ''}`} style={refreshing ? undefined : { transform: `rotate(${distance * 3.6}deg)` }}>
      <IconLoader2 size={24} stroke={2} aria-hidden="true" />
    </span>
  </div>;
}
