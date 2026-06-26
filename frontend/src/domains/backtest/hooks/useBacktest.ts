/**
 * useBacktest — 回测 React Query hooks
 *
 * v3.9: 移除手写 backtestApi.ts，所有 API 调用走 orval 生成的 raw 函数（P0-10）。
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6 + ADR-005 单一真相源。
 * 对应后端 backend/presentation/api/v1/backtests.py
 *
 * 保留的业务逻辑：
 * - 结果缓存（qc.setQueryData 写 ['backtest','result',...] / ['backtest','multi',...]）
 * - 列表失效（qc.invalidateQueries(['backtest','list'])）
 *
 * WS 同步：useWsQuerySync 监听 backtest_result 消息会自动 invalidate
 * ['backtest', 'result', ...] 与 ['backtest', 'list']。
 */

import { useMutation, useQueryClient } from '@tanstack/react-query';
import {
  runBacktestApiV1BacktestRunPost,
  multiStrategyApiV1BacktestMultiPost,
} from '@infrastructure/api/generated/lianghuaQuantAPI';
import type {
  MultiStrategyRequest,
  MultiStrategyResponse,
  RunBacktestRequest,
  RunBacktestResponse,
} from '../types';

/** 单次回测 Mutation */
export function useRunBacktest() {
  const qc = useQueryClient();
  return useMutation<RunBacktestResponse, unknown, RunBacktestRequest>({
    mutationFn: (params) =>
      runBacktestApiV1BacktestRunPost({
        code: params.code,
        strategy: params.strategy,
        kline_type: params.kline_type ?? 'K_DAY',
        params: params.params ?? {},
        initial_capital: params.initial_capital ?? 1_000_000,
        execution: params.execution ?? null,
      }) as Promise<RunBacktestResponse>,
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
  return useMutation<MultiStrategyResponse, unknown, MultiStrategyRequest>({
    mutationFn: (params) =>
      multiStrategyApiV1BacktestMultiPost({
        code: params.code,
        kline_type: params.kline_type ?? 'K_DAY',
        strategies: params.strategies,
        initial_capital: params.initial_capital ?? 1_000_000,
        execution: params.execution ?? null,
      }) as Promise<MultiStrategyResponse>,
    onSuccess: (data, variables) => {
      qc.setQueryData(['backtest', 'multi', variables.code, variables.kline_type ?? 'K_DAY'], data);
    },
  });
}
