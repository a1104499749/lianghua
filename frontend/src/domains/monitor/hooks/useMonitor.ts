/**
 * useMonitor — 监控（告警）React Query hooks
 *
 * v3.9: 移除手写 monitorApi.ts，所有 API 调用走 orval 生成的 raw 函数（P0-10）。
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6 + ADR-005 单一真相源。
 * 对应后端 backend/presentation/api/v1/alerts.py
 *
 * 保留的业务逻辑：
 * - 缓存策略（staleTime / gcTime / retry）
 * - 创建规则后失效 rules + stats 缓存
 * - 异常检测结果写入 ['monitor','anomaly',...] 缓存
 *
 * WS 同步：useWsQuerySync 监听 alert_triggered 消息会自动 invalidate
 * ['monitor', 'alerts'] 与 ['monitor', 'markers']。
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  listRulesApiV1AlertRulesGet,
  listLogsApiV1AlertLogsGet,
  statsApiV1AlertStatsGet,
  createRuleApiV1AlertRulesPost,
  detectAnomalyApiV1AlertAnomalyDetectPost,
} from '@infrastructure/api/generated/lianghuaQuantAPI';
import type {
  AlertLogListResponse,
  AlertRule,
  AlertRuleListResponse,
  AlertStats,
  CreateAlertRuleRequest,
  DetectAnomalyRequest,
  DetectAnomalyResponse,
  ListAlertLogsParams,
  ListAlertRulesParams,
} from '../types';

/** 告警规则列表 Query */
export function useAlertRules(params?: ListAlertRulesParams) {
  return useQuery<AlertRuleListResponse>({
    queryKey: ['monitor', 'rules', params?.code ?? ''],
    queryFn: ({ signal }) =>
      listRulesApiV1AlertRulesGet(
        { code: params?.code ?? '' },
        undefined,
        signal,
      ) as Promise<AlertRuleListResponse>,
    staleTime: 30_000,
    gcTime: 5 * 60_000,
    retry: 1,
  });
}

/** 告警日志列表 Query */
export function useAlertLogs(params?: ListAlertLogsParams) {
  return useQuery<AlertLogListResponse>({
    queryKey: ['monitor', 'logs', params?.code ?? '', params?.limit ?? 100],
    queryFn: ({ signal }) =>
      listLogsApiV1AlertLogsGet(
        { code: params?.code ?? '', limit: params?.limit ?? 100 },
        undefined,
        signal,
      ) as Promise<AlertLogListResponse>,
    staleTime: 10_000, // 告警日志频繁更新
    gcTime: 60_000,
    retry: 1,
  });
}

/** 告警统计 Query */
export function useAlertStats() {
  return useQuery<AlertStats>({
    queryKey: ['monitor', 'stats'],
    queryFn: ({ signal }) =>
      statsApiV1AlertStatsGet(undefined, signal) as Promise<AlertStats>,
    staleTime: 30_000,
    retry: 1,
  });
}

/** 创建告警规则 Mutation */
export function useCreateAlertRule() {
  const qc = useQueryClient();
  return useMutation<AlertRule, unknown, CreateAlertRuleRequest>({
    mutationFn: (payload) =>
      createRuleApiV1AlertRulesPost({
        rule_id: payload.rule_id,
        code: payload.code,
        rule_type: payload.rule_type,
        rule_name: payload.rule_name,
        threshold: payload.threshold,
        enabled: payload.enabled,
        created_at: payload.created_at,
        notify_channels: payload.notify_channels,
        description: payload.description,
      }) as Promise<AlertRule>,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['monitor', 'rules'] });
      qc.invalidateQueries({ queryKey: ['monitor', 'stats'] });
    },
  });
}

/** 异常检测 Mutation */
export function useDetectAnomaly() {
  const qc = useQueryClient();
  return useMutation<DetectAnomalyResponse, unknown, DetectAnomalyRequest>({
    mutationFn: (params) =>
      detectAnomalyApiV1AlertAnomalyDetectPost({
        code: params.code,
        kline_type: params.kline_type ?? 'K_DAY',
      }) as Promise<DetectAnomalyResponse>,
    onSuccess: (data, variables) => {
      qc.setQueryData(['monitor', 'anomaly', variables.code, variables.kline_type ?? 'K_DAY'], data);
    },
  });
}
