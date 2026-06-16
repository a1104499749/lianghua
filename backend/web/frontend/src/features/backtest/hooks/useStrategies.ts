/**
 * useStrategies - 策略清单 / 策略分析 React Query Hooks
 *
 * 数据流（2 个 orval hook）：
 * - GET /api/strategies/list                 → useStrategyCards
 * - GET /api/backtest_results?strategy_id=…  → useStrategyAnalysis
 *
 * 降级策略：
 * - /api/strategies/list 失败 → 用 `BUILTIN_STRATEGIES` 兜底
 * - /api/backtest_results 失败 → 抛出错误由调用方处理
 */

import { useQuery } from '@tanstack/react-query';
import {
  useStrategiesListApiStrategiesListGet,
  useGetBacktestResultsApiBacktestResultsGet,
} from '@/api/generated';
import { unwrap } from '@/lib/transforms/event';
import { BUILT_IN_STRATEGIES } from '@/types/strategy-plugin';
import type { StrategyCard } from '@/types/strategy-plugin';
import type { StrategyAnalysisResult } from '@/types/strategy';
import { STALE_TIMES } from '@/config/constants';

/** 拉取策略清单（后端失败时降级到本地静态目录） */
export function useStrategyCards() {
  const query = useStrategiesListApiStrategiesListGet({
    query: {
      staleTime: STALE_TIMES.backtest,
      select: (resp: unknown) => {
        const data = unwrap<{ strategies?: StrategyCard[] }>(resp);
        if (data?.strategies && data.strategies.length > 0) {
          return data.strategies;
        }
        // 降级到本地静态目录
        return BUILT_IN_STRATEGIES;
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

/** 拉取策略分析结果（按 code + strategy 过滤 backtest_results） */
export function useStrategyAnalysis(code: string, strategyId: string | null) {
  const query = useGetBacktestResultsApiBacktestResultsGet(
    { code: code || undefined, strategy: strategyId ?? undefined } as never,
    {
      query: {
        staleTime: STALE_TIMES.backtest,
        enabled: !!code && !!strategyId,
        select: (resp: unknown) => {
          const list = unwrap<StrategyAnalysisResult[]>(resp) ?? [];
          return list.find((r) => r.strategy_id === strategyId) ?? null;
        },
      },
    },
  );
  return {
    data: query.data,
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
  };
}
