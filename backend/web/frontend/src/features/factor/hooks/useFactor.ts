/**
 * useFactor - Hook for factor analysis operations.
 *
 * 完全 orval 化：所有 API 调用走 orval 生成的 React Query Hook。
 *
 * 关键点：
 * - query hook 通过 select 解包 orval 的 Response200.data，让上层拿到裸数据
 * - mutation hook 包装 mutate/mutateAsync，把后端 snake_case 字段映射成前端 camelCase
 *   参数，把 Response200.data 解包成业务类型
 */

import { useQueryClient } from '@tanstack/react-query';
import {
  useListFactorsApiFactorsListGet,
  useCalculateFactorApiFactorsCalculatePost,
  useIcAnalysisApiFactorsIcAnalysisPost,
  useLayerBacktestApiFactorsLayerBacktestPost,
  useFactorDecayApiFactorsFactorDecayPost,
  usePickStocksApiFactorsPickStocksPost,
  useClearFactorCacheApiFactorsClearCachePost,
} from '@/api/generated';
import type {
  FactorCalcRequest,
  FactorInfo,
  ICAnalysisResult,
  LayerBacktestResult,
  FactorDecayResult,
  StockPickerConfig,
  StockPickerResponse,
} from '@/types/factor';
import { STALE_TIMES } from '@/config/constants';

/**
 * 解包 orval Response200.data 工具函数
 */
function unwrapData<T>(resp: unknown): T | undefined {
  return (resp as { data?: T })?.data;
}

/** Get available factors — select 解包使 data 直接是 FactorInfo[] */
export function useFactors() {
  return useListFactorsApiFactorsListGet({
    query: {
      staleTime: STALE_TIMES.factors,
      select: (resp) => unwrapData<FactorInfo[]>(resp) ?? [],
    },
  });
}

/** Calculate factor values */
export function useCalculateFactor() {
  const queryClient = useQueryClient();
  return useCalculateFactorApiFactorsCalculatePost({
    mutation: {
      onSuccess: () => {
        queryClient.invalidateQueries({ queryKey: ['/api/factors'] });
      },
    },
  });
}

/** IC analysis */
export function useICAnalysis() {
  return useIcAnalysisApiFactorsIcAnalysisPost();
}

/** Layer backtest */
export function useLayerBacktest() {
  return useLayerBacktestApiFactorsLayerBacktestPost();
}

/** Factor decay analysis */
export function useFactorDecay() {
  return useFactorDecayApiFactorsFactorDecayPost();
}

/** Multi-factor stock picker */
export function useStockPicker() {
  return usePickStocksApiFactorsPickStocksPost();
}

/** Clear factor cache */
export function useClearFactorCache() {
  const queryClient = useQueryClient();
  return useClearFactorCacheApiFactorsClearCachePost({
    mutation: {
      onSuccess: () => {
        queryClient.invalidateQueries({ queryKey: ['/api/factors'] });
      },
    },
  });
}

// Re-export for convenience
export type { FactorCalcRequest, StockPickerConfig, FactorInfo, ICAnalysisResult, LayerBacktestResult, FactorDecayResult, StockPickerResponse };
