/**
 * portfolioApi — 组合（持仓/订单/资金）API 客户端
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.5
 *
 * 所有方法走 shared/services/apiClient（自动解包 {code, data, message}）。
 * 后端路由前缀：/api/v1/portfolio
 */

import { apiClient } from '@shared/services/apiClient';
import type { KLineMarker } from '@shared/types/kline';

export type { KLineMarker };

/** 持仓明细 */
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

/** 组合状态 */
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

/** 订单 */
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

/** 成交记录 */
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

export interface StatementSyncResult {
  trades: unknown;
  positions: unknown;
}

export interface TradeSummaryByStock {
  code: string;
  name?: string;
  count: number;
  buy_amount: number;
  sell_amount: number;
}

export interface TradeSummaryByType {
  type: string;
  count: number;
}

export interface TradesSummary {
  total_count: number;
  by_type: TradeSummaryByType[];
  by_stock: TradeSummaryByStock[];
  date_range: { start: string; end: string };
}

export const portfolioApi = {
  /** 查询持仓明细列表 */
  async getPositions(): Promise<Position[]> {
    const data = await apiClient.get<{ positions: Position[] }>('/api/v1/portfolio/positions');
    return data.positions ?? [];
  },

  /** 查询组合状态 */
  async getStatus(): Promise<PortfolioStatus> {
    return apiClient.get<PortfolioStatus>('/api/v1/portfolio/status');
  },

  /** 查询订单列表 */
  async getOrders(params?: { code?: string; status?: string; limit?: number }): Promise<Order[]> {
    const data = await apiClient.get<{ orders: Order[] }>('/api/v1/portfolio/orders', { params });
    return data.orders ?? [];
  },

  /** 查询成交记录 */
  async getTrades(params?: { code?: string; limit?: number }): Promise<Trade[]> {
    const data = await apiClient.get<{ trades: Trade[] }>('/api/v1/portfolio/trades', { params });
    return data.trades ?? [];
  },

  /** 从对账单 JSON 同步真实成交与持仓 */
  async syncStatements(): Promise<StatementSyncResult> {
    return apiClient.post<StatementSyncResult>('/api/v1/portfolio/statements/sync');
  },

  /** 查询某只股票的成交 K 线 markers */
  async getTradeMarkers(code: string): Promise<KLineMarker[]> {
    const data = await apiClient.get<{ markers: KLineMarker[] }>(`/api/v1/portfolio/trades/kline_markers/${code}`);
    return data.markers ?? [];
  },

  /** 查询成交记录统计摘要 */
  async getTradesSummary(): Promise<TradesSummary> {
    return apiClient.get<TradesSummary>('/api/v1/portfolio/trades/summary');
  },

  /** 提交订单（含风控校验） */
  async submitOrder(payload: {
    code: string;
    side: 'buy' | 'sell';
    shares: number;
    price: number;
    order_type?: 'market' | 'limit';
    time_key?: string;
  }): Promise<unknown> {
    return apiClient.post('/api/v1/portfolio/orders/submit', payload);
  },

  /** 撮合执行订单 */
  async executeOrder(payload: {
    order_id: string;
    current_price: number;
    current_date?: string;
    is_shanghai?: boolean;
  }): Promise<unknown> {
    return apiClient.post('/api/v1/portfolio/orders/execute', payload);
  },

  /** 撤销订单 */
  async cancelOrder(order_id: string): Promise<unknown> {
    return apiClient.post('/api/v1/portfolio/orders/cancel', { order_id });
  },
};
