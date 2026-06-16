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
 * Reference: old project src/config/queryClient.ts (staleTime 30s, retry 2)
 * V3 takes the more aggressive staleTime to reduce redundant fetches.
 */

import { QueryClient } from '@tanstack/react-query';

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

export default queryClient;
