/**
 * useFactor — 因子 React Query hooks
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/factors.py
 */

import { useAppStore } from '@shared/store/useAppStore';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { factorApi } from '../services/factorApi';
import type {
  BestFactorsRequest,
  FactorEvaluateRequest,
  FactorFullEvaluationRequest,
  FactorNameRequest,
} from '../types';

/** 因子列表 Query（无依赖，可全局缓存） */
export function useFactorList() {
  return useQuery({
    queryKey: ['factor', 'list'],
    queryFn: () => factorApi.listFactors(),
    staleTime: 5 * 60_000, // 因子列表稳定，5 分钟内不重新拉取
    gcTime: 30 * 60_000,
    retry: 1,
  });
}

const FACTOR_PROGRESS_ID = 'factor-compute';

/** 单因子评价 Mutation（按需触发，结果缓存到 queryClient） */
export function useFactorEvaluate() {
  const qc = useQueryClient();
  const updateProgress = useAppStore((s) => s.updateSystemProgress);
  const removeProgress = useAppStore((s) => s.removeSystemProgress);
  return useMutation({
    mutationFn: (params: FactorEvaluateRequest) => factorApi.evaluate(params),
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
  return useMutation({
    mutationFn: (params: FactorFullEvaluationRequest) => factorApi.fullEvaluation(params),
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
  return useMutation({
    mutationFn: (params: BestFactorsRequest) => factorApi.bestFactors(params),
    onSuccess: (data, variables) => {
      qc.setQueryData(['factor', 'best', variables.code, variables.top_n ?? 5], data);
    },
  });
}

/** LLM 因子命名 Mutation（Phase 7） */
export function useNameFactor() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (params: FactorNameRequest) => factorApi.nameFactor(params),
    onSuccess: (data, variables) => {
      qc.setQueryData(['factor', 'name', variables.factor], data);
    },
  });
}
