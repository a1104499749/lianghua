/**
 * riskApi — 风控配置/开仓校验/出场监控/风险指标 API 客户端
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/risks.py
 *
 * 所有方法走 @shared/services/apiClient（自动解包 {code, data, message}）。
 * 后端路由前缀：/api/v1/risk
 */

import { apiClient } from '@shared/services/apiClient';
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

export const riskApi = {
  /** GET /risk/profile — 获取风控配置 */
  async getProfile(): Promise<RiskProfile> {
    return apiClient.get<RiskProfile>('/api/v1/risk/profile');
  },

  /** POST /risk/profile — 更新风控配置 */
  async updateProfile(payload: UpdateRiskProfileRequest): Promise<RiskProfile> {
    return apiClient.post<RiskProfile>('/api/v1/risk/profile', payload);
  },

  /** POST /risk/check/entry — 开仓风控检查 */
  async checkEntry(payload: CheckEntryRequest): Promise<RiskCheckResult> {
    return apiClient.post<RiskCheckResult>('/api/v1/risk/check/entry', {
      code: payload.code,
      name: payload.name ?? '',
      price: payload.price,
      shares: payload.shares,
    });
  },

  /** POST /risk/check/exit — 出场风控检查 */
  async checkExit(payload: CheckExitRequest): Promise<RiskCheckResult> {
    return apiClient.post<RiskCheckResult>('/api/v1/risk/check/exit', {
      code: payload.code,
      current_price: payload.current_price,
    });
  },

  /** POST /risk/check/concentration — 集中度检查 */
  async checkConcentration(payload: CheckConcentrationRequest): Promise<RiskCheckResult> {
    return apiClient.post<RiskCheckResult>('/api/v1/risk/check/concentration', {
      positions: payload.positions,
      sector_map: payload.sector_map,
    });
  },

  /** POST /risk/check/drawdown — 回撤检查 */
  async checkDrawdown(payload: CheckDrawdownRequest): Promise<RiskCheckResult> {
    return apiClient.post<RiskCheckResult>('/api/v1/risk/check/drawdown', {
      equity_curve: payload.equity_curve,
    });
  },

  /** POST /risk/metrics — 风险指标评估 */
  async evaluateMetrics(payload: EvaluateRiskMetricsRequest): Promise<RiskMetricsResult> {
    return apiClient.post<RiskMetricsResult>('/api/v1/risk/metrics', {
      equity_curve: payload.equity_curve,
    });
  },
};
