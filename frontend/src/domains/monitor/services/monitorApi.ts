/**
 * monitorApi — 告警规则/日志/统计/异常检测 API 客户端
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/alerts.py
 *
 * 所有方法走 @shared/services/apiClient（自动解包 {code, data, message}）。
 * 后端路由前缀：/api/v1/alert
 */

import { apiClient } from '@shared/services/apiClient';
import type {
  AlertLogListResponse,
  AlertRule,
  AlertRuleListResponse,
  AlertStats,
  CreateAlertRuleRequest,
  DetectAnomalyRequest,
  DetectAnomalyResponse,
} from '../types';

export interface ListAlertRulesParams {
  /** 股票代码过滤（空字符串 = 全部） */
  code?: string;
}

export interface ListAlertLogsParams {
  /** 股票代码过滤 */
  code?: string;
  /** 返回条数，默认 100 */
  limit?: number;
}

export const monitorApi = {
  /** POST /alert/rules — 创建告警规则 */
  async createRule(payload: CreateAlertRuleRequest): Promise<AlertRule> {
    return apiClient.post<AlertRule>('/api/v1/alert/rules', payload);
  },

  /** GET /alert/rules — 查询告警规则 */
  async listRules(params?: ListAlertRulesParams): Promise<AlertRuleListResponse> {
    return apiClient.get<AlertRuleListResponse>('/api/v1/alert/rules', {
      params: { code: params?.code ?? '' },
    });
  },

  /** GET /alert/logs — 查询告警日志 */
  async listLogs(params?: ListAlertLogsParams): Promise<AlertLogListResponse> {
    return apiClient.get<AlertLogListResponse>('/api/v1/alert/logs', {
      params: {
        code: params?.code ?? '',
        limit: params?.limit ?? 100,
      },
    });
  },

  /** GET /alert/stats — 告警统计 */
  async getStats(): Promise<AlertStats> {
    return apiClient.get<AlertStats>('/api/v1/alert/stats');
  },

  /** POST /alert/anomaly/detect — 异常检测 */
  async detectAnomaly(params: DetectAnomalyRequest): Promise<DetectAnomalyResponse> {
    return apiClient.post<DetectAnomalyResponse>('/api/v1/alert/anomaly/detect', {
      code: params.code,
      kline_type: params.kline_type ?? 'K_DAY',
    });
  },
};
