/**
 * reportApi — PnL/持仓/交易/HTML 报告 API 客户端
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/reports.py
 *
 * 所有方法走 @shared/services/apiClient（自动解包 {code, data, message}）。
 * 后端路由前缀：/api/v1/report
 */

import { apiClient } from '@shared/services/apiClient';
import type {
  GeneratePnlReportRequest,
  GeneratePositionReportRequest,
  GenerateTradeReportRequest,
  ReportHtmlResponse,
  ReportListResponse,
  ReportResponse,
  ReportType,
} from '../types';

export interface ListReportsParams {
  /** 报告类型过滤（PNL/POSITION/TRADE，空 = 全部） */
  report_type?: ReportType | '';
  /** 返回条数，默认 100 */
  limit?: number;
}

export const reportApi = {
  /** POST /report/pnl — 生成 PnL 报告 */
  async generatePnl(params: GeneratePnlReportRequest): Promise<ReportResponse> {
    return apiClient.post<ReportResponse>('/api/v1/report/pnl', {
      backtest_result: params.backtest_result,
      risk_metrics: params.risk_metrics ?? null,
      benchmark_result: params.benchmark_result ?? null,
      title: params.title ?? 'PnL 损益归因报告',
    });
  },

  /** POST /report/positions — 生成持仓报告 */
  async generatePositions(params: GeneratePositionReportRequest): Promise<ReportResponse> {
    return apiClient.post<ReportResponse>('/api/v1/report/positions', {
      positions: params.positions,
      title: params.title ?? '持仓分析报告',
    });
  },

  /** POST /report/trades — 生成交易报告 */
  async generateTrades(params: GenerateTradeReportRequest): Promise<ReportResponse> {
    return apiClient.post<ReportResponse>('/api/v1/report/trades', {
      trades: params.trades,
      title: params.title ?? '交易记录报告',
    });
  },

  /** GET /report/list — 列出报告 */
  async listReports(params?: ListReportsParams): Promise<ReportListResponse> {
    return apiClient.get<ReportListResponse>('/api/v1/report/list', {
      params: {
        report_type: params?.report_type ?? '',
        limit: params?.limit ?? 100,
      },
    });
  },

  /** GET /report/{report_id}/html — 下载报告 HTML */
  async getReportHtml(reportId: string): Promise<ReportHtmlResponse> {
    return apiClient.get<ReportHtmlResponse>(`/api/v1/report/${reportId}/html`);
  },
};
