/**
 * useBacktest — 回测 React Query hooks
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/backtests.py
 *
 * WS 同步：useWsQuerySync 监听 backtest_result 消息会自动 invalidate
 * ['backtest', 'result', ...] 与 ['backtest', 'list']。
 */

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { backtestApi } from '../services/backtestApi';
import type { MultiStrategyRequest, RunBacktestRequest } from '../types';

/** 单次回测 Mutation */
export function useRunBacktest() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (params: RunBacktestRequest) => backtestApi.run(params),
    onSuccess: (data, variables) => {
      qc.setQueryData(
        ['backtest', 'result', variables.code, variables.strategy, variables.kline_type ?? 'K_DAY'],
        data,
      );
      qc.invalidateQueries({ queryKey: ['backtest', 'list'] });
    },
  });
}

/** 多策略对比 Mutation */
export function useMultiStrategyBacktest() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (params: MultiStrategyRequest) => backtestApi.multi(params),
    onSuccess: (data, variables) => {
      qc.setQueryData(
        ['backtest', 'multi', variables.code, variables.kline_type ?? 'K_DAY'],
        data,
      );
    },
  });
}
