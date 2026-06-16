/**
 * Trade record types.
 */

/** Trade direction */
export type TradeDirection = 'buy' | 'sell' | 'other';

/** Trade category (more granular than direction) */
export type TradeCategory =
  | 'stock_buy'      // 证券买入
  | 'stock_sell'     // 证券卖出
  | 'dividend'       // 红利入账, 利息归本
  | 'bonus_share'    // 基金红股, 红股入账
  | 'ipo'            // 新股申购, 中签缴款
  | 'transfer'       // 转入, 转出
  | 'fee'            // 手续费, 印花税
  | 'other';         // 其他

/** Single trade record */
export interface TradeRecord {
  id: string;
  settle_date: string;
  business_type: string;
  code: string;
  name: string;
  price: number;
  quantity: number;
  amount: number;
  commission: number;
  source: string;
  direction: TradeDirection;
  category: TradeCategory;
}

/** Trade summary statistics */
export interface TradeSummary {
  total_count: number;
  buy_count: number;
  sell_count: number;
  date_range: { start: string; end: string };
  by_stock: TradeByStock[];
}

/** Trade stats grouped by stock (backend response) */
export interface TradeByStock {
  code: string;
  name: string;
  trade_count: number;
  buy_amount: number;
  sell_amount: number;
  net_amount: number;
}

/** Trade filter parameters */
export interface TradeFilter {
  code?: string;
  direction?: TradeDirection;
  category?: string;
  start_date?: string;
  end_date?: string;
  page?: number;
  pageSize?: number;
}

/** K-line trade markers (LWC v5: arrowUp/arrowDown/circle/square) */
export interface TradeMarker {
  time: string;
  position: 'aboveBar' | 'belowBar' | 'inBar';
  color: string;
  shape: 'arrowUp' | 'arrowDown' | 'circle' | 'square';
  text: string;
  price?: number;
}

/** Trade markers response for chart overlay */
export interface TradeMarkersResponse {
  code: string;
  markers: TradeMarker[];
}

/** Holdings record (from /api/trades/holdings) */
export interface HoldingRecord {
  code: string;
  name: string;
  quantity: number;
  avg_cost: number;
  current_price: number;
  market_value: number;
  unrealized_pnl: number;
  unrealized_pnl_pct: number;
}

/** Holding (alias for HoldingRecord, for compatibility) */
export type Holding = HoldingRecord;

/** Market snapshot item (real-time price data) */
export interface Snapshot {
  code: string;
  name: string;
  price: number;
  open: number;
  high: number;
  low: number;
  prevClose: number;
  change: number;
  changePercent: number;
  volume: number;
  turnover: number;
}

/** Calculated PnL result */
export interface PnlResult {
  weightedAvgCost: number;
  unrealizedPnl: number;
  unrealizedPnlPct: number;
}

/** Trade performance 4-Gauge response (Phase 4) */
export interface TradePerformance {
  total_pnl: number;
  win_rate: number;
  max_drawdown_pct: number;
  annual_return_pct: number;
  total_closed_trades: number;
  winning_trades: number;
  losing_trades: number;
  thresholds: {
    win_rate: number;
    max_drawdown: number;
  };
}

/** Monthly PnL data point (Phase 4 heatmap) */
export interface MonthlyPnl {
  year_month: string;
  pnl: number;
  trade_count: number;
}

/** Monthly PnL response (Phase 4 heatmap) */
export interface MonthlyPnlResponse {
  months: MonthlyPnl[];
  min_pnl: number;
  max_pnl: number;
}

/**
 * Market snapshot item (returned by POST /api/market_snapshot).
 * Real-time price data for a single stock.
 */
export interface MarketSnapshotItem {
  code: string;
  name: string;
  price: number;
  open: number;
  high: number;
  low: number;
  prevClose: number;
  change: number;
  changePercent: number;
  volume: number;
  turnover: number;
}
