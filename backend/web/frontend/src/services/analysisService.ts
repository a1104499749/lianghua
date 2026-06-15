/**
 * Phase 4 增强分析 API 服务
 *
 * 集中调用 6 个新增接口（对齐 docs/ui/03_UI详细设计与实施路线图.md 附录 A）：
 *   - /api/risk/dashboard           风险仪表盘 4 Gauge
 *   - /api/finance/metrics          财务核心指标卡片
 *   - /api/finance/trend            财务指标趋势
 *   - /api/finance/peer-comparison  同业对标
 *   - /api/trades/performance       业绩 Gauge
 *   - /api/trades/monthly-pnl       月度盈亏热力图
 */

import apiClient from './apiClient';
import type { RiskDashboard } from '@/types/risk';
import type {
  FinanceMetricsResponse,
  FinanceTrendResponse,
  FinancePeerResponse,
  FinanceMetricKey,
} from '@/types/finance';
import type { TradePerformance, MonthlyPnlResponse } from '@/types/trade';

export const analysisService = {
  /** 风险仪表盘 4 Gauge */
  getRiskDashboard: (): Promise<RiskDashboard> =>
    apiClient.get<RiskDashboard>('/api/risk/dashboard'),

  /** 财务核心指标卡片（5 个） */
  getFinanceMetrics: (code: string): Promise<FinanceMetricsResponse> =>
    apiClient.get<FinanceMetricsResponse>('/api/finance/metrics', { params: { code } }),

  /** 财务指标趋势 */
  getFinanceTrend: (code: string, metric: FinanceMetricKey): Promise<FinanceTrendResponse> =>
    apiClient.get<FinanceTrendResponse>('/api/finance/trend', { params: { code, metric } }),

  /** 同业对标 */
  getPeerComparison: (code: string, peers?: string[]): Promise<FinancePeerResponse> =>
    apiClient.get<FinancePeerResponse>('/api/finance/peer-comparison', {
      params: { code, peers: (peers ?? []).join(',') || undefined },
    }),

  /** 业绩 Gauge（4 个） */
  getTradePerformance: (): Promise<TradePerformance> =>
    apiClient.get<TradePerformance>('/api/trades/performance'),

  /** 月度盈亏热力图 */
  getMonthlyPnl: (): Promise<MonthlyPnlResponse> =>
    apiClient.get<MonthlyPnlResponse>('/api/trades/monthly-pnl'),
};

export default analysisService;
