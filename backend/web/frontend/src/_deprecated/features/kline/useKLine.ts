/**
 * useKLine hook - K-line data management.
 * Handles data fetching, loading states, and chart state.
 */

import { useCallback, useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { klineService } from '../../services/klineService';
import type { KLineDataPoint, KLineParams } from '../../types/kline';
import type { StockInfo, KLinePeriod } from '../../types/common';

interface UseKLineOptions {
  stock: StockInfo;
  period: KLinePeriod;
  startDate?: string;
  endDate?: string;
  limit?: number;
  enabled?: boolean;
}

interface UseKLineReturn {
  data: KLineDataPoint[];
  isLoading: boolean;
  error: Error | null;
  refetch: () => void;
  dataCount: number;
  lastUpdate: string;
}

/**
 * Hook for fetching and managing K-line data.
 *
 * @example
 * ```tsx
 * const { data, isLoading } = useKLine({
 *   stock: { code: 'SH.601138', name: '工业富联', market: 'SH' },
 *   period: 'day',
 * });
 * ```
 */
export function useKLine(options: UseKLineOptions): UseKLineReturn {
  const { stock, period, startDate, endDate, limit, enabled = true } = options;

  const params = useMemo<KLineParams>(
    () => ({
      type: period,
      start_date: startDate,
      end_date: endDate,
      limit,
    }),
    [period, startDate, endDate, limit],
  );

  const {
    data,
    isLoading,
    error,
    refetch,
  } = useQuery<KLineDataPoint[], Error>({
    queryKey: ['kline', stock.code, period, startDate, endDate],
    queryFn: () => klineService.getKLine(stock.code, params),
    enabled: enabled && !!stock.code,
    staleTime: 60_000,
    placeholderData: (prev) => prev,
  });

  const dataCount = data?.length ?? 0;
  const lastUpdate = new Date().toLocaleString('zh-CN');

  const handleRefetch = useCallback(() => {
    refetch();
  }, [refetch]);

  return {
    data: data ?? [],
    isLoading,
    error: error as Error | null,
    refetch: handleRefetch,
    dataCount,
    lastUpdate,
  };
}
