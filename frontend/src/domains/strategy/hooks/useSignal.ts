/**
 * useSignal — 信号组合 React Query hooks（因子评分 / 信号扫描 / 规则 CRUD / 相关性）
 *
 * v3.9: 移除手写 signalApi.ts，所有 API 调用走 orval 生成的 raw 函数（P0-10）。
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6 + ADR-005 单一真相源。
 * 对应后端 backend/presentation/api/v1/signals.py
 *
 * 因子评分用于 K 线面板 markers 可视化（v3.0 K 线中枢 §7）。
 *
 * 保留的业务逻辑：
 * - useFactorScore：30s staleTime + enabled by code
 * - useBatchFactorScore：onSuccess 写入每个 code 的单点查询缓存
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  getFactorScoreApiV1SignalScoreCodeGet,
  batchFactorScoreApiV1SignalScoreBatchPost,
  scanSignalsApiV1SignalScanPost,
  listRulesApiV1SignalRulesGet,
  listTemplatesApiV1SignalTemplatesGet,
  signalHistoryApiV1SignalHistoryGet,
  signalStatsApiV1SignalStatsGet,
  correlationAnalysisApiV1SignalCorrelationPost,
} from '@infrastructure/api/generated/lianghuaQuantAPI';
import type {
  BatchFactorScoreRequest,
  BatchFactorScoreResponse,
  CorrelationRequest,
  FactorScoreResponse,
  ScanSignalsRequest,
} from '../types';

/** 因子评分 Query（K 线面板 markers 数据源） */
export function useFactorScore(code: string | null | undefined, period = 'K_DAY') {
  return useQuery<FactorScoreResponse>({
    queryKey: ['signal', 'score', code, period],
    queryFn: ({ signal }) =>
      getFactorScoreApiV1SignalScoreCodeGet(
        code as string,
        { period },
        undefined,
        signal,
      ) as Promise<FactorScoreResponse>,
    enabled: !!code,
    staleTime: 30_000, // 30s 内不重复请求
    gcTime: 5 * 60_000,
    retry: 1,
  });
}

/** 批量因子评分 Mutation（用于自选股批量评分；onSuccess 写入每个 code 的单点缓存） */
export function useBatchFactorScore() {
  const qc = useQueryClient();
  return useMutation<BatchFactorScoreResponse, unknown, BatchFactorScoreRequest>({
    mutationFn: (params) =>
      batchFactorScoreApiV1SignalScoreBatchPost({
        codes: params.codes,
        period: params.period ?? 'K_DAY',
      }) as Promise<BatchFactorScoreResponse>,
    onSuccess: (data, variables) => {
      // 写入每个 code 的单点查询缓存
      for (const result of data.results) {
        qc.setQueryData(['signal', 'score', result.code, variables.period ?? 'K_DAY'], result);
      }
    },
  });
}

/** 信号扫描 Mutation */
export function useScanSignals() {
  return useMutation<unknown, unknown, ScanSignalsRequest>({
    mutationFn: (params) =>
      scanSignalsApiV1SignalScanPost({
        code: params.code,
        kline_type: params.kline_type ?? 'K_DAY',
        rule_ids: params.rule_ids,
      }) as Promise<unknown>,
  });
}

/** 信号规则列表 Query */
export function useSignalRules() {
  return useQuery<unknown>({
    queryKey: ['signal', 'rules'],
    queryFn: ({ signal }) =>
      listRulesApiV1SignalRulesGet(undefined, signal) as Promise<unknown>,
    staleTime: 60_000,
  });
}

/** 信号模板列表 Query */
export function useSignalTemplates() {
  return useQuery<unknown>({
    queryKey: ['signal', 'templates'],
    queryFn: ({ signal }) =>
      listTemplatesApiV1SignalTemplatesGet(undefined, signal) as Promise<unknown>,
    staleTime: 5 * 60_000,
  });
}

/** 信号历史 Query */
export function useSignalHistory(
  params: { code?: string; rule_id?: string; limit?: number } = {},
) {
  return useQuery<unknown>({
    queryKey: ['signal', 'history', params.code, params.rule_id, params.limit],
    queryFn: ({ signal }) =>
      signalHistoryApiV1SignalHistoryGet(params, undefined, signal) as Promise<unknown>,
    staleTime: 30_000,
  });
}

/** 信号统计 Query */
export function useSignalStats() {
  return useQuery<unknown>({
    queryKey: ['signal', 'stats'],
    queryFn: ({ signal }) =>
      signalStatsApiV1SignalStatsGet(undefined, signal) as Promise<unknown>,
    staleTime: 60_000,
  });
}

/** 因子相关性分析 Mutation */
export function useAnalyzeCorrelation() {
  return useMutation<unknown, unknown, CorrelationRequest>({
    mutationFn: (params) =>
      correlationAnalysisApiV1SignalCorrelationPost({
        code: params.code,
        kline_type: params.kline_type ?? 'K_DAY',
        factor_names: params.factor_names,
        threshold: params.threshold ?? 0.5,
      }) as Promise<unknown>,
  });
}
