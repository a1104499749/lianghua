/**
 * useFactor — 因子 React Query hooks
 *
 * v3.9: 移除手写 factorApi.ts，所有 API 调用走 orval 生成的 raw 函数（P0-10）。
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6 + ADR-005 单一真相源。
 * 对应后端 backend/presentation/api/v1/factors.py
 *
 * 保留的业务逻辑：
 * - 进度上报（useAppStore.updateSystemProgress）
 * - 结果缓存（qc.setQueryData）
 *
 * 已移除的死端点（后端不存在）：
 * - useFactorICAnalysis（GET /factor/ic_analysis/{factor}）
 * - useFactorLayeredBacktest（GET /factor/layered_backtest/{factor}）
 * - useFactorDecayAnalysis（GET /factor/decay_analysis/{factor}）
 */

import { useAppStore } from '@shared/store/useAppStore';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  listFactorsApiV1FactorListGet,
  evaluateFactorApiV1FactorEvaluatePost,
  fullEvaluationApiV1FactorFullEvaluationPost,
  bestFactorsApiV1FactorBestPost,
  nameFactorApiV1FactorNamePost,
  correlationAnalysisApiV1SignalCorrelationPost,
} from '@infrastructure/api/generated/lianghuaQuantAPI';
import type {
  BestFactorsRequest,
  FactorEvaluateRequest,
  FactorFullEvaluationRequest,
  FactorNameRequest,
  FactorListResponse,
  FactorEvaluationResult,
  FactorFullEvaluationResponse,
  BestFactorsResponse,
  FactorNameResponse,
  FactorCorrelationResult,
} from '../types';

const FACTOR_PROGRESS_ID = 'factor-compute';

/** 因子列表 Query（无依赖，可全局缓存） */
export function useFactorList() {
  return useQuery<FactorListResponse>({
    queryKey: ['factor', 'list'],
    queryFn: ({ signal }) =>
      listFactorsApiV1FactorListGet(undefined, signal) as Promise<FactorListResponse>,
    staleTime: 5 * 60_000,
    gcTime: 30 * 60_000,
    retry: 1,
  });
}

/** 单因子评价 Mutation（按需触发，结果缓存到 queryClient） */
export function useFactorEvaluate() {
  const qc = useQueryClient();
  const updateProgress = useAppStore((s) => s.updateSystemProgress);
  const removeProgress = useAppStore((s) => s.removeSystemProgress);
  return useMutation<FactorEvaluationResult, unknown, FactorEvaluateRequest>({
    mutationFn: (params) =>
      evaluateFactorApiV1FactorEvaluatePost({
        code: params.code,
        kline_type: params.kline_type ?? 'K_DAY',
        factor: params.factor,
        forward_days: params.forward_days ?? 5,
        include_decay: params.include_decay ?? true,
      }) as Promise<FactorEvaluationResult>,
    onMutate: () => {
      updateProgress(FACTOR_PROGRESS_ID, '因子计算中…', 30);
    },
    onSuccess: (data, variables) => {
      updateProgress(FACTOR_PROGRESS_ID, '因子计算完成', 100);
      setTimeout(() => removeProgress(FACTOR_PROGRESS_ID), 2000);
      qc.setQueryData(
        ['factor', 'evaluate', variables.code, variables.factor, variables.forward_days ?? 5],
        data,
      );
    },
    onError: () => {
      removeProgress(FACTOR_PROGRESS_ID);
    },
  });
}

/** 批量因子评价 Mutation */
export function useFactorFullEvaluation() {
  const qc = useQueryClient();
  const updateProgress = useAppStore((s) => s.updateSystemProgress);
  const removeProgress = useAppStore((s) => s.removeSystemProgress);
  return useMutation<FactorFullEvaluationResponse, unknown, FactorFullEvaluationRequest>({
    mutationFn: (params) =>
      fullEvaluationApiV1FactorFullEvaluationPost({
        code: params.code,
        kline_type: params.kline_type ?? 'K_DAY',
        factors: params.factors,
      }) as Promise<FactorFullEvaluationResponse>,
    onMutate: () => {
      updateProgress(FACTOR_PROGRESS_ID, '批量因子计算中…', 20);
    },
    onSuccess: (data, variables) => {
      updateProgress(FACTOR_PROGRESS_ID, '批量因子计算完成', 100);
      setTimeout(() => removeProgress(FACTOR_PROGRESS_ID), 2000);
      qc.setQueryData(['factor', 'full_evaluation', variables.code, variables.factors], data);
    },
    onError: () => {
      removeProgress(FACTOR_PROGRESS_ID);
    },
  });
}

/** 最优因子 Mutation */
export function useBestFactors() {
  const qc = useQueryClient();
  return useMutation<BestFactorsResponse, unknown, BestFactorsRequest>({
    mutationFn: (params) =>
      bestFactorsApiV1FactorBestPost({
        code: params.code,
        kline_type: params.kline_type ?? 'K_DAY',
        top_n: params.top_n ?? 5,
      }) as Promise<BestFactorsResponse>,
    onSuccess: (data, variables) => {
      qc.setQueryData(['factor', 'best', variables.code, variables.top_n ?? 5], data);
    },
  });
}

/** LLM 因子命名 Mutation（Phase 7） */
export function useNameFactor() {
  const qc = useQueryClient();
  return useMutation<FactorNameResponse, unknown, FactorNameRequest>({
    mutationFn: (params) =>
      nameFactorApiV1FactorNamePost({
        factor: params.factor,
        code: params.code,
        kline_type: params.kline_type ?? 'K_DAY',
      }) as Promise<FactorNameResponse>,
    onSuccess: (data, variables) => {
      qc.setQueryData(['factor', 'name', variables.factor], data);
    },
  });
}

/** 因子相关性矩阵 Query（POST /signals/correlation，幂等计算用 Query 语义） */
export function useFactorCorrelation(params?: {
  code?: string;
  kline_type?: string;
  factors?: string[];
}) {
  return useQuery<FactorCorrelationResult>({
    queryKey: ['factor', 'correlation', params?.code, params?.kline_type, params?.factors],
    queryFn: () =>
      correlationAnalysisApiV1SignalCorrelationPost({
        code: params?.code ?? '',
        kline_type: params?.kline_type ?? 'K_DAY',
        factor_names: params?.factors ?? null,
        threshold: 0.5,
      }) as Promise<FactorCorrelationResult>,
    staleTime: 5 * 60_000,
    retry: 1,
  });
}
