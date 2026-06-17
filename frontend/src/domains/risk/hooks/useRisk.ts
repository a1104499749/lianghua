/**
 * useRisk — 风险 React Query hooks
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/risks.py
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { riskApi } from '../services/riskApi';
import type {
  CheckConcentrationRequest,
  CheckDrawdownRequest,
  CheckEntryRequest,
  CheckExitRequest,
  EvaluateRiskMetricsRequest,
  UpdateRiskProfileRequest,
} from '../types';

/** 风控配置 Query */
export function useRiskProfile() {
  return useQuery({
    queryKey: ['risk', 'profile'],
    queryFn: () => riskApi.getProfile(),
    staleTime: 60_000,
    gcTime: 5 * 60_000,
    retry: 1,
  });
}

/** 更新风控配置 Mutation */
export function useUpdateRiskProfile() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: UpdateRiskProfileRequest) => riskApi.updateProfile(payload),
    onSuccess: (data) => {
      qc.setQueryData(['risk', 'profile'], data);
    },
  });
}

/** 开仓风控检查 Mutation */
export function useCheckEntry() {
  return useMutation({
    mutationFn: (payload: CheckEntryRequest) => riskApi.checkEntry(payload),
  });
}

/** 出场风控检查 Mutation */
export function useCheckExit() {
  return useMutation({
    mutationFn: (payload: CheckExitRequest) => riskApi.checkExit(payload),
  });
}

/** 集中度检查 Mutation */
export function useCheckConcentration() {
  return useMutation({
    mutationFn: (payload: CheckConcentrationRequest) => riskApi.checkConcentration(payload),
  });
}

/** 回撤检查 Mutation */
export function useCheckDrawdown() {
  return useMutation({
    mutationFn: (payload: CheckDrawdownRequest) => riskApi.checkDrawdown(payload),
  });
}

/** 风险指标评估 Mutation */
export function useEvaluateRiskMetrics() {
  return useMutation({
    mutationFn: (payload: EvaluateRiskMetricsRequest) => riskApi.evaluateMetrics(payload),
  });
}
