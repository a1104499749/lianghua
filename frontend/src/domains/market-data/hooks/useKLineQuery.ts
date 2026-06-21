/**
 * useKLineQuery - React Query hook for K-line data.
 *
 * Container-layer hook: wraps `klineApi.getKLine` with React Query.
 * Engine and Container layers both consume this hook.
 *
 * Cache key: ['kline', code, kline_type, start, end, adjust, count]
 *
 * v2.0 优化：使用 keepPreviousData，切股票时图表保留旧数据，
 * 避免 K 线主图每次都闪 Loading（详见 docs/数据流深度分析与性能优化方案-v2.md §4.2）
 */
import { type UseQueryResult, keepPreviousData, useQuery } from '@tanstack/react-query';
import { type GetKLineParams, type GetKLineResponse, klineApi } from '../services/klineApi';

export function useKLineQuery(params: GetKLineParams | null): UseQueryResult<GetKLineResponse, Error> {
  return useQuery({
    queryKey: ['kline', params?.code, params?.kline_type, params?.start, params?.end, params?.adjust, params?.count],
    queryFn: () => {
      if (!params) throw new Error('useKLineQuery: params is null');
      return klineApi.getKLine(params);
    },
    enabled: !!params && !!params.code,
    staleTime: 60_000, // 1 minute for intraday, longer for daily
    gcTime: 5 * 60_000,
    placeholderData: keepPreviousData, // ✅ v2.0: 切股票/切周期时保留旧数据，图表不闪烁
  });
}
