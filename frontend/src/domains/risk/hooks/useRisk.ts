/**
 * useRisk — 风险 React Query hooks
 *
 * v3.9: 移除手写 riskApi.ts，所有 API 调用走 orval 生成的 raw 函数（P0-10）。
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6 + ADR-005 单一真相源。
 * 对应后端 backend/presentation/api/v1/risks.py
 *
 * 保留的业务逻辑：
 * - profile 缓存（qc.setQueryData 写 ['risk','profile']）
 * - profile Query staleTime 60s
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  getProfileApiV1RiskProfileGet,
  updateProfileApiV1RiskProfilePost,
  checkEntryApiV1RiskCheckEntryPost,
  checkExitApiV1RiskCheckExitPost,
  checkConcentrationApiV1RiskCheckConcentrationPost,
  checkDrawdownApiV1RiskCheckDrawdownPost,
  evaluateMetricsApiV1RiskMetricsPost,
} from '@infrastructure/api/generated/lianghuaQuantAPI';
import type {
  CheckConcentrationRequest,
  CheckDrawdownRequest,
  CheckEntryRequest,
  CheckExitRequest,
  EvaluateRiskMetricsRequest,
  RiskCheckResult,
  RiskMetricsResult,
  RiskProfile,
  UpdateRiskProfileRequest,
} from '../types';

/** 风控配置 Query */
export function useRiskProfile() {
  return useQuery<RiskProfile>({
    queryKey: ['risk', 'profile'],
    queryFn: ({ signal }) =>
      getProfileApiV1RiskProfileGet(undefined, signal) as Promise<RiskProfile>,
    staleTime: 60_000,
    gcTime: 5 * 60_000,
    retry: 1,
  });
}

/** 更新风控配置 Mutation */
export function useUpdateRiskProfile() {
  const qc = useQueryClient();
  return useMutation<RiskProfile, unknown, UpdateRiskProfileRequest>({
    mutationFn: (payload) =>
      updateProfileApiV1RiskProfilePost({
        stop_loss_pct: payload.stop_loss_pct,
        take_profit_pct: payload.take_profit_pct,
        max_drawdown_pct: payload.max_drawdown_pct,
        max_single_position: payload.max_single_position,
        max_sector_exposure: payload.max_sector_exposure,
      }) as Promise<RiskProfile>,
    onSuccess: (data) => {
      qc.setQueryData(['risk', 'profile'], data);
    },
  });
}

/** 开仓风控检查 Mutation */
export function useCheckEntry() {
  return useMutation<RiskCheckResult, unknown, CheckEntryRequest>({
    mutationFn: (payload) =>
      checkEntryApiV1RiskCheckEntryPost({
        code: payload.code,
        name: payload.name ?? '',
        price: payload.price,
        shares: payload.shares,
      }) as Promise<RiskCheckResult>,
  });
}

/** 出场风控检查 Mutation */
export function useCheckExit() {
  return useMutation<RiskCheckResult, unknown, CheckExitRequest>({
    mutationFn: (payload) =>
      checkExitApiV1RiskCheckExitPost({
        code: payload.code,
        current_price: payload.current_price,
      }) as Promise<RiskCheckResult>,
  });
}

/** 集中度检查 Mutation */
export function useCheckConcentration() {
  return useMutation<RiskCheckResult, unknown, CheckConcentrationRequest>({
    mutationFn: (payload) =>
      checkConcentrationApiV1RiskCheckConcentrationPost({
        positions: payload.positions,
        sector_map: payload.sector_map,
      }) as Promise<RiskCheckResult>,
  });
}

/** 回撤检查 Mutation */
export function useCheckDrawdown() {
  return useMutation<RiskCheckResult, unknown, CheckDrawdownRequest>({
    mutationFn: (payload) =>
      checkDrawdownApiV1RiskCheckDrawdownPost({
        equity_curve: payload.equity_curve,
      }) as Promise<RiskCheckResult>,
  });
}

/** 风险指标评估 Mutation */
export function useEvaluateRiskMetrics() {
  return useMutation<RiskMetricsResult, unknown, EvaluateRiskMetricsRequest>({
    mutationFn: (payload) =>
      evaluateMetricsApiV1RiskMetricsPost({
        equity_curve: payload.equity_curve,
      }) as Promise<RiskMetricsResult>,
  });
}
