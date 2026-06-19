/**
 * signalApi — 信号组合 API 客户端（因子评分 / 信号扫描 / 规则 CRUD / 相关性）
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/signals.py
 *
 * 所有方法走 @shared/services/apiClient（自动解包 {code, data, message}）。
 * 后端路由前缀：/api/v1/signal
 */

import { apiClient } from '@shared/services/apiClient';
import type {
  BatchFactorScoreResponse,
  FactorScoreResponse,
} from '../types';

export interface BatchFactorScoreRequest {
  /** 股票代码列表 */
  codes: string[];
  /** K 线周期，默认 "K_DAY" */
  period?: string;
}

export interface ScanSignalsRequest {
  /** 股票代码 */
  code: string;
  /** K 线周期，默认 "K_DAY" */
  kline_type?: string;
  /** 规则 ID 列表（可选，未传则使用全部规则） */
  rule_ids?: string[];
}

export interface CorrelationRequest {
  /** 股票代码 */
  code: string;
  /** K 线周期，默认 "K_DAY" */
  kline_type?: string;
  /** 因子名列表（可选） */
  factor_names?: string[];
  /** 相关性阈值，默认 0.5 */
  threshold?: number;
}

export const signalApi = {
  /** GET /signal/score/{code} — 获取因子评分（最新评分 + 最近60根历史） */
  async getFactorScore(code: string, period = 'K_DAY'): Promise<FactorScoreResponse> {
    return apiClient.get<FactorScoreResponse>(`/api/v1/signal/score/${encodeURIComponent(code)}`, {
      params: { period },
    });
  },

  /** POST /signal/score/batch — 批量获取因子评分 */
  async batchFactorScore(params: BatchFactorScoreRequest): Promise<BatchFactorScoreResponse> {
    return apiClient.post<BatchFactorScoreResponse>('/api/v1/signal/score/batch', {
      codes: params.codes,
      period: params.period ?? 'K_DAY',
    });
  },

  /** POST /signal/scan — 扫描信号（使用规则引擎） */
  async scanSignals(params: ScanSignalsRequest) {
    return apiClient.post('/api/v1/signal/scan', {
      code: params.code,
      kline_type: params.kline_type ?? 'K_DAY',
      rule_ids: params.rule_ids,
    });
  },

  /** GET /signal/rules — 列出所有信号规则 */
  async listRules() {
    return apiClient.get('/api/v1/signal/rules');
  },

  /** GET /signal/rules/{rule_id} — 获取单条信号规则 */
  async getRule(ruleId: string) {
    return apiClient.get(`/api/v1/signal/rules/${encodeURIComponent(ruleId)}`);
  },

  /** POST /signal/rules — 创建自定义信号规则 */
  async createRule(payload: Record<string, unknown>) {
    return apiClient.post('/api/v1/signal/rules', payload);
  },

  /** PUT /signal/rules/{rule_id} — 更新信号规则 */
  async updateRule(ruleId: string, payload: Record<string, unknown>) {
    return apiClient.put(`/api/v1/signal/rules/${encodeURIComponent(ruleId)}`, { ...payload, id: ruleId });
  },

  /** DELETE /signal/rules/{rule_id} — 删除信号规则 */
  async deleteRule(ruleId: string) {
    return apiClient.delete(`/api/v1/signal/rules/${encodeURIComponent(ruleId)}`);
  },

  /** GET /signal/templates — 列出内置信号模板 */
  async listTemplates() {
    return apiClient.get('/api/v1/signal/templates');
  },

  /** GET /signal/history — 查询历史信号 */
  async getSignalHistory(params: { code?: string; rule_id?: string; limit?: number } = {}) {
    return apiClient.get('/api/v1/signal/history', { params });
  },

  /** GET /signal/stats — 信号统计 */
  async getSignalStats() {
    return apiClient.get('/api/v1/signal/stats');
  },

  /** POST /signal/correlation — 因子相关性分析 */
  async analyzeCorrelation(params: CorrelationRequest) {
    return apiClient.post('/api/v1/signal/correlation', {
      code: params.code,
      kline_type: params.kline_type ?? 'K_DAY',
      factor_names: params.factor_names,
      threshold: params.threshold ?? 0.5,
    });
  },
};
