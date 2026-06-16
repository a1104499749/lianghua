/**
 * useTrades - 交易记录 React Query Hooks
 *
 * 数据流（7 个端点，全部由 orval 生成）：
 * - GET  /api/trades                  → useTrades (useTradesApiTradesGet)
 * - GET  /api/trades/summary          → useTradeSummary
 * - GET  /api/trades/holdings         → useHoldings
 * - GET  /api/trades/kline_markers/{code} → useTradeMarkers
 * - POST /api/trades/sync             → useSyncTrades (mutation)
 * - GET  /api/trades/performance      → useTradePerformance (Phase 4)
 * - GET  /api/trades/monthly_pnl      → useMonthlyPnl (Phase 4)
 *
 * 业务转换：业务侧（中文 business_type 解析、字段归一化）放在 `lib/transforms/trade.ts`。
 */

import { useMemo } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import {
  useGetTradesApiTradesGet,
  useGetTradeSummaryApiTradesSummaryGet,
  useGetHoldingsApiTradesHoldingsGet,
  useGetKlineMarkersApiTradesKlineMarkersCodeGet,
  useSyncTradesApiTradesSyncPost,
  useTradesPerformanceApiTradesPerformanceGet,
  useTradesMonthlyPnlApiTradesMonthlyPnlGet,
} from '@/api/generated';
import { unwrap } from '@/lib/transforms/event';
import {
  buildTradesQueryParams,
  transformTrades,
  transformTradeSummary,
  transformHoldings,
  transformTradePerformance,
  transformMonthlyPnl,
} from '@/lib/transforms/trade';
import type {
  TradeFilter,
  TradeSummary,
  HoldingRecord,
  TradeMarkersResponse,
  TradePerformance,
  MonthlyPnlResponse,
} from '@/types/trade';
import { STALE_TIMES } from '@/config/constants';

/** Get trade records */
export function useTrades(filter?: TradeFilter) {
  const params = useMemo(() => buildTradesQueryParams(filter), [filter]);
  const query = useGetTradesApiTradesGet(params, {
    query: {
      staleTime: STALE_TIMES.trades,
      select: (resp: unknown) => transformTrades(unwrap<unknown>(resp), filter),
    },
  });
  return {
    data: query.data,
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
  };
}

/** Get trade summary */
export function useTradeSummary(filter?: TradeFilter) {
  const query = useGetTradeSummaryApiTradesSummaryGet({
    query: {
      staleTime: STALE_TIMES.trades,
      select: (resp: unknown) => transformTradeSummary(unwrap<unknown>(resp)),
    },
  });
  return {
    data: query.data as TradeSummary | undefined,
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
  };
}

/** Get holdings */
export function useHoldings() {
  const query = useGetHoldingsApiTradesHoldingsGet(undefined, {
    query: {
      staleTime: STALE_TIMES.trades,
      select: (resp: unknown) => transformHoldings(unwrap<unknown>(resp)),
    },
  });
  return {
    data: (query.data ?? []) as HoldingRecord[],
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
  };
}

/** Get K-line markers for trade overlay */
export function useTradeMarkers(code: string) {
  const query = useGetKlineMarkersApiTradesKlineMarkersCodeGet(code, {
    query: {
      staleTime: STALE_TIMES.trades,
      enabled: !!code,
      select: (resp: unknown) => {
        const data = unwrap<TradeMarkersResponse>(resp);
        return {
          code: data?.code ?? code,
          markers: Array.isArray(data?.markers) ? data.markers : [],
        } as TradeMarkersResponse;
      },
    },
  });
  return {
    data: query.data,
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
  };
}

/** Sync trades mutation */
export function useSyncTrades() {
  const queryClient = useQueryClient();
  const mutation = useSyncTradesApiTradesSyncPost({
    mutation: {
      onSuccess: () => {
        queryClient.invalidateQueries({ queryKey: ['/api/trades'] });
        queryClient.invalidateQueries({ queryKey: ['/api/trades/summary'] });
        queryClient.invalidateQueries({ queryKey: ['/api/trades/holdings'] });
        queryClient.invalidateQueries({ queryKey: ['/api/trades/performance'] });
        queryClient.invalidateQueries({ queryKey: ['/api/trades/monthly-pnl'] });
      },
    },
  });
  return {
    mutate: () => {
      mutation.mutate(undefined);
    },
    isPending: mutation.isPending,
    isSuccess: mutation.isSuccess,
    isError: mutation.isError,
    error: mutation.error,
  };
}

// ── Phase 4: 业绩 4-Gauge + 月度热力图 ─────────────────────

/** Phase 4: 业绩 4-Gauge */
export function useTradePerformance() {
  const query = useTradesPerformanceApiTradesPerformanceGet({
    query: {
      staleTime: STALE_TIMES.trades,
      select: (resp: unknown) => transformTradePerformance(unwrap<unknown>(resp)),
    },
  });
  return {
    data: query.data as TradePerformance | undefined,
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
  };
}

/** Phase 4: 月度盈亏热力图 */
export function useMonthlyPnl() {
  const query = useTradesMonthlyPnlApiTradesMonthlyPnlGet({
    query: {
      staleTime: STALE_TIMES.trades,
      select: (resp: unknown) => transformMonthlyPnl(unwrap<unknown>(resp)),
    },
  });
  return {
    data: query.data as MonthlyPnlResponse | undefined,
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
  };
}
