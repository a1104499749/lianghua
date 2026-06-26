/**
 * portfolio 领域类型定义
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.5
 * 对应后端 backend/presentation/api/v1/portfolio.py
 *
 * v3.9: 从 services/portfolioApi.ts 迁移至此（P0-10，移除手写 service 层）。
 */

/** K 线 Marker（复用共享类型，与 8 领域统一格式对齐） */
export type { KLineMarker } from '@shared/types/kline';

/** 持仓明细（GET /api/v1/portfolio/positions → data.positions[]） */
export interface Position {
  code: string;
  name?: string;
  shares: number;
  available_shares: number;
  entry_price: number;
  current_price: number;
  market_value: number;
  unrealized_pnl: number;
  unrealized_pnl_pct: number;
  realized_pnl: number;
  side: string;
}

/** 组合状态（GET /api/v1/portfolio/status） */
export interface PortfolioStatus {
  cash_available: number;
  cash_frozen: number;
  cash_total: number;
  position_count: number;
  market_value: number;
  total_value: number;
  realized_pnl: number;
  unrealized_pnl: number;
  total_pnl: number;
}

/** 订单（GET /api/v1/portfolio/orders → data.orders[]） */
export interface Order {
  order_id: string;
  code: string;
  side: string;
  order_type: string;
  shares: number;
  filled_shares: number;
  price: number;
  avg_filled_price: number;
  status: string;
  created_at: string;
}

/** 成交记录（GET /api/v1/portfolio/trades → data.trades[]） */
export interface Trade {
  trade_id: string;
  order_id: string;
  code: string;
  name?: string;
  side: string;
  business_type?: string;
  price: number;
  shares: number;
  amount?: number;
  timestamp: string;
  settle_date?: string;
  commission: number;
  stamp_tax: number;
  transfer_fee: number;
  cash_flow: number;
  source_pdf?: string;
}

/** 对账单同步结果（POST /api/v1/portfolio/statements/sync） */
export interface StatementSyncResult {
  trades: unknown;
  positions: unknown;
}

/** 成交按股票汇总 */
export interface TradeSummaryByStock {
  code: string;
  name?: string;
  count: number;
  buy_amount: number;
  sell_amount: number;
}

/** 成交按类型汇总 */
export interface TradeSummaryByType {
  type: string;
  count: number;
}

/** 成交统计摘要（GET /api/v1/portfolio/trades/summary） */
export interface TradesSummary {
  total_count: number;
  by_type: TradeSummaryByType[];
  by_stock: TradeSummaryByStock[];
  date_range: { start: string; end: string };
}

/** 提交订单请求（POST /api/v1/portfolio/orders/submit） */
export interface SubmitOrderRequest {
  code: string;
  side: 'buy' | 'sell';
  shares: number;
  price: number;
  order_type?: 'market' | 'limit';
  time_key?: string;
}

/** 撮合执行订单请求（POST /api/v1/portfolio/orders/execute） */
export interface ExecuteOrderRequest {
  order_id: string;
  current_price: number;
  current_date?: string;
  is_shanghai?: boolean;
}
