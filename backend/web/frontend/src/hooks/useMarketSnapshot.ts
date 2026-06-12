/**
 * useMarketSnapshot - Hook for fetching real-time market snapshots.
 *
 * Fetches real-time price data for a list of stock codes.
 * Uses React Query for caching and auto-refresh.
 *
 * Features:
 * - Auto-fetch on codes change
 * - 30-second auto-refresh (refetchInterval)
 * - Stale time 30 seconds (don't refetch if data is fresh)
 * - Returns snapshot map: { [code]: Snapshot }
 */

import { useQuery } from '@tanstack/react-query';
import { klineService } from '@/services/klineService';
import type { Snapshot } from '@/types/trade';

interface UseMarketSnapshotResult {
  snapshot: Record<string, Snapshot>;
  isLoading: boolean;
  error: Error | null;
  refetch: () => Promise<any>;
}

/**
 * Hook to fetch real-time market snapshots for given stock codes.
 *
 * @param codes - Array of stock codes (e.g., ['SH.600519', 'SZ.000001'])
 * @returns Snapshot data, loading state, error, and refetch function
 */
export function useMarketSnapshot(codes: string[]): UseMarketSnapshotResult {
  const {
    data,
    isLoading,
    error,
    refetch,
  } = useQuery({
    queryKey: ['marketSnapshot', [...codes].sort().join(',')],
    queryFn: async () => {
      if (!codes || codes.length === 0) return {};

      try {
        const snapshots = await klineService.getMarketSnapshot(codes);

        // Convert array to map: { [code]: Snapshot }
        const snapshotMap: Record<string, Snapshot> = {};
        for (const item of snapshots) {
          snapshotMap[item.code] = {
            code: item.code,
            name: item.name,
            price: item.price,
            open: item.open,
            high: item.high,
            low: item.low,
            prevClose: item.prevClose,
            change: item.change,
            changePercent: item.changePercent,
            volume: item.volume,
            turnover: item.turnover,
          };
        }

        return snapshotMap;
      } catch (err) {
        console.error('[useMarketSnapshot] Fetch failed:', err);
        throw err;
      }
    },
    enabled: codes.length > 0,
    refetchInterval: 30000, // Auto-refresh every 30 seconds
    staleTime: 30000, // Consider data fresh for 30 seconds
    retry: 2,
    retryDelay: 1000,
  });

  return {
    snapshot: data || {},
    isLoading,
    error: error as Error | null,
    refetch,
  };
}

export default useMarketSnapshot;
