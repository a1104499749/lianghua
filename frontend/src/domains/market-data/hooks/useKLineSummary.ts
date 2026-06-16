/**
 * useKLineSummary — K 线摘要查询（基于 klineApi.getKLineSummary）
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v1.md §4.1
 *   - 调用后端 GET /api/v1/market-data/summary
 *   - 用于 ChartPanel 顶部显示"起止日期/累计收益"
 */
import { type UseQueryResult, useQuery } from '@tanstack/react-query';
import { type KLineSummary, klineApi } from '../services/klineApi';
import type { KLinePeriod } from '../types/KLinePeriod';

export function useKLineSummary(
  code: string | null,
  kline_type: KLinePeriod = 'K_DAY',
): UseQueryResult<KLineSummary, Error> {
  return useQuery({
    queryKey: ['kline-summary', code, kline_type],
    queryFn: () => {
      if (!code) throw new Error('useKLineSummary: code is null');
      return klineApi.getKLineSummary(code, kline_type);
    },
    enabled: !!code,
    staleTime: 60_000,
  });
}
