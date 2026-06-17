/**
 * useMonitor — 监控（告警）React Query hooks
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/alerts.py
 *
 * WS 同步：useWsQuerySync 监听 alert_triggered 消息会自动 invalidate
 * ['monitor', 'alerts'] 与 ['monitor', 'markers']。
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { monitorApi, type ListAlertLogsParams, type ListAlertRulesParams } from '../services/monitorApi';
import type { CreateAlertRuleRequest, DetectAnomalyRequest } from '../types';

/** 告警规则列表 Query */
export function useAlertRules(params?: ListAlertRulesParams) {
  return useQuery({
    queryKey: ['monitor', 'rules', params?.code ?? ''],
    queryFn: () => monitorApi.listRules(params),
    staleTime: 30_000,
    gcTime: 5 * 60_000,
    retry: 1,
  });
}

/** 告警日志列表 Query */
export function useAlertLogs(params?: ListAlertLogsParams) {
  return useQuery({
    queryKey: ['monitor', 'logs', params?.code ?? '', params?.limit ?? 100],
    queryFn: () => monitorApi.listLogs(params),
    staleTime: 10_000, // 告警日志频繁更新
    gcTime: 60_000,
    retry: 1,
  });
}

/** 告警统计 Query */
export function useAlertStats() {
  return useQuery({
    queryKey: ['monitor', 'stats'],
    queryFn: () => monitorApi.getStats(),
    staleTime: 30_000,
    retry: 1,
  });
}

/** 创建告警规则 Mutation */
export function useCreateAlertRule() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: CreateAlertRuleRequest) => monitorApi.createRule(payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['monitor', 'rules'] });
      qc.invalidateQueries({ queryKey: ['monitor', 'stats'] });
    },
  });
}

/** 异常检测 Mutation */
export function useDetectAnomaly() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (params: DetectAnomalyRequest) => monitorApi.detectAnomaly(params),
    onSuccess: (data, variables) => {
      qc.setQueryData(['monitor', 'anomaly', variables.code, variables.kline_type ?? 'K_DAY'], data);
    },
  });
}
