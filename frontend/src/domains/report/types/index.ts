/**
 * 报告 领域类型定义
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/reports.py
 */

/** 报告类型 */
export type ReportType = 'pnl' | 'position' | 'trade' | 'backtest' | 'portfolio';

/** 报告列表查询参数（GET /report/list） */
export interface ListReportsParams {
  /** 报告类型过滤（PNL/POSITION/TRADE，空 = 全部） */
  report_type?: ReportType | '';
  /** 返回条数，默认 100 */
  limit?: number;
}

/** PnL 报告生成请求（POST /report/pnl） */
export interface GeneratePnlReportRequest {
  /** 回测结果对象 */
  backtest_result: Record<string, unknown>;
  /** 风险指标（可选） */
  risk_metrics?: Record<string, unknown> | null;
  /** 基准对比结果（可选） */
  benchmark_result?: Record<string, unknown> | null;
  /** 报告标题，默认 "PnL 损益归因报告" */
  title?: string;
}

/** 持仓报告生成请求（POST /report/positions） */
export interface GeneratePositionReportRequest {
  /** 持仓列表 */
  positions: Array<Record<string, unknown>>;
  /** 报告标题，默认 "持仓分析报告" */
  title?: string;
}

/** 交易报告生成请求（POST /report/trades） */
export interface GenerateTradeReportRequest {
  /** 交易记录列表 */
  trades: Array<Record<string, unknown>>;
  /** 报告标题，默认 "交易记录报告" */
  title?: string;
}

/** 报告元数据（GET /report/list 元素） */
export interface ReportMeta {
  /** 报告 ID */
  report_id: string;
  /** 报告类型 */
  report_type: ReportType;
  /** 标题 */
  title: string;
  /** 创建时间 ISO */
  created_at: string;
  /** 关联股票代码（可选） */
  code?: string;
  /** 关联策略名（可选） */
  strategy?: string;
  /** 摘要 */
  summary?: string;
  [key: string]: unknown;
}

/** 报告列表响应（GET /report/list） */
export interface ReportListResponse {
  reports: ReportMeta[];
  count: number;
}

/** 报告 HTML 响应（GET /report/{report_id}/html） */
export interface ReportHtmlResponse {
  report_id: string;
  html: string;
}

/** 通用报告响应（POST /report/pnl, /positions, /trades）
 *
 * 后端 svc.export_to_dict(report) 返回报告对象字典
 */
export interface ReportResponse {
  [key: string]: unknown;
}
