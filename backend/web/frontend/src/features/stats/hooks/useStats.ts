/**
 * useStats - Hook for statistics operations.
 */

import { useApiQuery } from '@/hooks/useApi';
import { statsService } from '@/services/statsService';
import type { StatsParams } from '@/types/stats';
import { STALE_TIMES } from '@/config/constants';

/** Get statistics for a stock */
export function useStockStats(code: string, params?: StatsParams) {
  return useApiQuery(
    ['stats', code, params],
    () => statsService.getStats(code, params),
    {
      staleTime: STALE_TIMES.stats,
      enabled: !!code,
    }
  );
}

/** Get intraday statistics */
export function useIntradayStats(code: string) {
  return useApiQuery(
    ['stats', 'intraday', code],
    () => statsService.getIntradayStats(code),
    {
      staleTime: STALE_TIMES.stats,
      enabled: !!code,
    }
  );
}

/** Get data summary */
export function useDataSummary() {
  return useApiQuery(
    ['stats', 'summary'],
    () => statsService.getDataSummary(),
    { staleTime: STALE_TIMES.stats }
  );
}
