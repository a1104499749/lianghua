/**
 * useSignal — 信号组合 React Query hooks（因子评分 / 信号扫描 / 规则 CRUD）
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/signals.py
 *
 * 因子评分用于 K 线面板 markers 可视化（v3.0 K 线中枢 §7）。
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { signalApi } from '../services/signalApi';
import type { BatchFactorScoreRequest } from '../services/signalApi';

/** 因子评分 Query（K 线面板 markers 数据源） */
export function useFactorScore(code: string | null | undefined, period = 'K_DAY') {
  return useQuery({
    queryKey: ['signal', 'score', code, period],
    queryFn: () => signalApi.getFactorScore(code as string, period),
    enabled: !!code,
    staleTime: 30_000, // 30s 内不重复请求
    gcTime: 5 * 60_000,
    retry: 1,
  });
}

/** 批量因子评分 Mutation（用于自选股批量评分） */
export function useBatchFactorScore() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (params: BatchFactorScoreRequest) => signalApi.batchFactorScore(params),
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
  return useMutation({
    mutationFn: signalApi.scanSignals,
  });
}

/** 信号规则列表 Query */
export function useSignalRules() {
  return useQuery({
    queryKey: ['signal', 'rules'],
    queryFn: () => signalApi.listRules(),
    staleTime: 60_000,
  });
}

/** 信号模板列表 Query */
export function useSignalTemplates() {
  return useQuery({
    queryKey: ['signal', 'templates'],
    queryFn: () => signalApi.listTemplates(),
    staleTime: 5 * 60_000,
  });
}

/** 信号历史 Query */
export function useSignalHistory(params: { code?: string; rule_id?: string; limit?: number } = {}) {
  return useQuery({
    queryKey: ['signal', 'history', params.code, params.rule_id, params.limit],
    queryFn: () => signalApi.getSignalHistory(params),
    staleTime: 30_000,
  });
}

/** 信号统计 Query */
export function useSignalStats() {
  return useQuery({
    queryKey: ['signal', 'stats'],
    queryFn: () => signalApi.getSignalStats(),
    staleTime: 60_000,
  });
}

/** 因子相关性分析 Mutation */
export function useAnalyzeCorrelation() {
  return useMutation({
    mutationFn: signalApi.analyzeCorrelation,
  });
}
