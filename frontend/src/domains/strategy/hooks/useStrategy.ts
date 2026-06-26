/**
 * useStrategy — 策略 React Query hooks
 *
 * v3.9: 移除手写 strategyApi.ts，所有 API 调用走 orval 生成的 raw 函数（P0-10）。
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6 + ADR-005 单一真相源。
 * 对应后端 backend/presentation/api/v1/strategies.py
 *
 * 保留的业务逻辑：
 * - 结果缓存（qc.setQueryData 写入 ['strategy','signals'|'backtest',...]）
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  listStrategiesApiV1StrategyListGet,
  generateSignalsApiV1StrategySignalsPost,
  backtestApiV1StrategyBacktestPost,
} from '@infrastructure/api/generated/lianghuaQuantAPI';
import type {
  GenerateSignalsRequest,
  GenerateSignalsResponse,
  StrategyBacktestRequest,
  StrategyBacktestResponse,
  StrategyListResponse,
} from '../types';

/** 策略列表 Query */
export function useStrategyList() {
  return useQuery<StrategyListResponse>({
    queryKey: ['strategy', 'list'],
    queryFn: ({ signal }) =>
      listStrategiesApiV1StrategyListGet(undefined, signal) as Promise<StrategyListResponse>,
    staleTime: 5 * 60_000,
    gcTime: 30 * 60_000,
    retry: 1,
  });
}

/** 信号生成 Mutation（结果缓存到 ['strategy','signals',...]） */
export function useGenerateSignals() {
  const qc = useQueryClient();
  return useMutation<GenerateSignalsResponse, unknown, GenerateSignalsRequest>({
    mutationFn: (params) =>
      generateSignalsApiV1StrategySignalsPost({
        code: params.code,
        strategy: params.strategy,
        kline_type: params.kline_type ?? 'K_DAY',
        params: params.params ?? {},
      }) as Promise<GenerateSignalsResponse>,
    onSuccess: (data, variables) => {
      qc.setQueryData(
        ['strategy', 'signals', variables.code, variables.strategy, variables.kline_type ?? 'K_DAY'],
        data,
      );
    },
  });
}

/** 单策略回测 Mutation（结果缓存到 ['strategy','backtest',...]） */
export function useStrategyBacktest() {
  const qc = useQueryClient();
  return useMutation<StrategyBacktestResponse, unknown, StrategyBacktestRequest>({
    mutationFn: (params) =>
      backtestApiV1StrategyBacktestPost({
        code: params.code,
        strategy: params.strategy,
        kline_type: params.kline_type ?? 'K_DAY',
        params: params.params ?? {},
        initial_capital: params.initial_capital ?? 1_000_000,
      }) as Promise<StrategyBacktestResponse>,
    onSuccess: (data, variables) => {
      qc.setQueryData(
        ['strategy', 'backtest', variables.code, variables.strategy, variables.kline_type ?? 'K_DAY'],
        data,
      );
    },
  });
}
