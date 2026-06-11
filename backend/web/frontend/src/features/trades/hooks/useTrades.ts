/**
 * useTrades - Hook for trade record operations.
 */

import { useApiQuery, useApiMutation } from '@/hooks/useApi';
import { tradeService } from '@/services/tradeService';
import type { TradeFilter } from '@/types/trade';
import { STALE_TIMES } from '@/config/constants';

/** Get trade records */
export function useTrades(filter?: TradeFilter) {
  return useApiQuery(
    ['trades', 'list', filter],
    () => tradeService.getTrades(filter),
    { staleTime: STALE_TIMES.trades }
  );
}

/** Get trade summary */
export function useTradeSummary() {
  return useApiQuery(
    ['trades', 'summary'],
    () => tradeService.getSummary(),
    { staleTime: STALE_TIMES.trades }
  );
}

/** Get holdings */
export function useHoldings() {
  return useApiQuery(
    ['trades', 'holdings'],
    () => tradeService.getHoldings(),
    { staleTime: STALE_TIMES.trades }
  );
}

/** Get K-line markers */
export function useTradeMarkers(code: string) {
  return useApiQuery(
    ['trades', 'markers', code],
    () => tradeService.getKLineMarkers(code),
    {
      staleTime: STALE_TIMES.trades,
      enabled: !!code,
    }
  );
}

/** Sync trades mutation */
export function useSyncTrades() {
  return useApiMutation(
    () => tradeService.syncTrades(),
    {
      invalidateKeys: [['trades', 'list'], ['trades', 'summary'], ['trades', 'holdings']],
    }
  );
}
