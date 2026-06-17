/**
 * useStrategy — 策略 React Query hooks
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/strategies.py
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { strategyApi } from '../services/strategyApi';
import type { GenerateSignalsRequest, StrategyBacktestRequest } from '../types';

/** 策略列表 Query */
export function useStrategyList() {
  return useQuery({
    queryKey: ['strategy', 'list'],
    queryFn: () => strategyApi.listStrategies(),
    staleTime: 5 * 60_000,
    gcTime: 30 * 60_000,
    retry: 1,
  });
}

/** 信号生成 Mutation */
export function useGenerateSignals() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (params: GenerateSignalsRequest) => strategyApi.generateSignals(params),
    onSuccess: (data, variables) => {
      qc.setQueryData(
        ['strategy', 'signals', variables.code, variables.strategy, variables.kline_type ?? 'K_DAY'],
        data,
      );
    },
  });
}

/** 单策略回测 Mutation */
export function useStrategyBacktest() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (params: StrategyBacktestRequest) => strategyApi.backtest(params),
    onSuccess: (data, variables) => {
      qc.setQueryData(
        ['strategy', 'backtest', variables.code, variables.strategy, variables.kline_type ?? 'K_DAY'],
        data,
      );
    },
  });
}
