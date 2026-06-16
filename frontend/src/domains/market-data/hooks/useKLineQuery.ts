/**
 * useKLineQuery - React Query hook for K-line data.
 *
 * Container-layer hook: wraps `klineApi.getKLine` with React Query.
 * Engine and Container layers both consume this hook.
 *
 * Cache key: ['kline', code, kline_type, start, end, adjust, count]
 */
import { type UseQueryResult, useQuery } from '@tanstack/react-query';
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
  });
}
