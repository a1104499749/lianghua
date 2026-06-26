/**
 * Shared React Query client.
 * Imported in main.tsx once, wraps <QueryClientProvider>.
 *
 * V3 §9.3:
 * - staleTime 5min (server data treated as fresh)
 * - gcTime 10min (cache eviction)
 * - refetchOnWindowFocus false (avoid surprise refetches during analysis)
 * - retry 2 (network blip tolerance)
 * - mutations retry 1
 *
 * V3.9 persistence: localStorage hydration for instant F5 reload
 * - K-line data, watchlist, snapshots are persisted to localStorage
 * - Hydrated on startup with stale-while-revalidate (show cached data immediately, refresh in background)
 *
 * Reference: old project src/config/queryClient.ts (staleTime 30s, retry 2)
 * V3 takes the more aggressive staleTime to reduce redundant fetches.
 */

import { QueryClient } from '@tanstack/react-query';

const PERSIST_KEY = 'lianghua-query-cache-v1';
const PERSIST_MAX_AGE = 30 * 60 * 1000;
const PERSIST_THROTTLE_MS = 2000;
const PERSIST_QUERY_KEY_PREFIXES = ['/api/v1/market-data/kline', '/api/v1/market-data/snapshot', '/api/v1/watchlist'];

function shouldPersistQuery(queryKey: unknown): boolean {
  if (!Array.isArray(queryKey)) return false;
  const key = typeof queryKey[0] === 'string' ? queryKey[0] : '';
  return PERSIST_QUERY_KEY_PREFIXES.some((prefix) => key.startsWith(prefix));
}

interface PersistedEntry {
  queryKey: readonly unknown[];
  data: unknown;
  dataUpdatedAt: number;
}

interface PersistedCache {
  timestamp: number;
  entries: PersistedEntry[];
}

function saveToLocalCache(client: QueryClient) {
  try {
    const entries: PersistedEntry[] = [];
    const queries = client.getQueryCache().getAll();
    for (const query of queries) {
      if (!shouldPersistQuery(query.queryKey)) continue;
      const state = query.state;
      if (!state.data) continue;
      entries.push({
        queryKey: query.queryKey as readonly unknown[],
        data: state.data,
        dataUpdatedAt: state.dataUpdatedAt,
      });
    }
    const cache: PersistedCache = {
      timestamp: Date.now(),
      entries,
    };
    localStorage.setItem(PERSIST_KEY, JSON.stringify(cache));
  } catch (err) {
    // localStorage 满或序列化失败时记录警告，不阻塞主流程
    console.warn('[queryClient] 缓存持久化失败:', err);
  }
}

function loadFromLocalCache(client: QueryClient) {
  try {
    const raw = localStorage.getItem(PERSIST_KEY);
    if (!raw) return;
    const cache: PersistedCache = JSON.parse(raw);
    if (!cache.entries || Date.now() - cache.timestamp > PERSIST_MAX_AGE) {
      localStorage.removeItem(PERSIST_KEY);
      return;
    }
    let restored = 0;
    for (const entry of cache.entries) {
      if (!shouldPersistQuery(entry.queryKey)) continue;
      client.setQueryData(entry.queryKey, entry.data, {
        updatedAt: entry.dataUpdatedAt,
      });
      restored++;
    }
  } catch (err) {
    // JSON 解析失败或缓存损坏时清理并记录警告
    console.warn('[queryClient] 缓存反序列化失败，已清理:', err);
    localStorage.removeItem(PERSIST_KEY);
  }
}

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 5 * 60 * 1000,
      gcTime: 10 * 60 * 1000,
      refetchOnWindowFocus: false,
      retry: 2,
    },
    mutations: {
      retry: 1,
    },
  },
});

let persistTimer: ReturnType<typeof setTimeout> | null = null;
function schedulePersist() {
  if (persistTimer) return;
  persistTimer = setTimeout(() => {
    persistTimer = null;
    saveToLocalCache(queryClient);
  }, PERSIST_THROTTLE_MS);
}

if (typeof window !== 'undefined') {
  loadFromLocalCache(queryClient);
  queryClient.getQueryCache().subscribe(() => {
    schedulePersist();
  });
}

export default queryClient;
