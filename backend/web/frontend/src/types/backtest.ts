/**
 * Backtest related types.
 */

/** Available backtest strategies */
export type BacktestStrategy = 'ma_cross' | 'multi_ma';

/** Backtest request parameters */
export interface BacktestParams {
  strategy: BacktestStrategy;
  fast_period?: number;
  slow_period?: number;
  ma_type?: 'MA' | 'EMA';
  kline_type?: string;
  start_date?: string;
  end_date?: string;
  initial_capital?: number;
}

/** Single trade record from backtest */
export interface BacktestTrade {
  time: string;
  type: 'buy' | 'sell';
  price: number;
  quantity: number;
  amount: number;
  pnl?: number;
  pnl_percent?: number;
}

/** Equity curve data point */
export interface EquityCurvePoint {
  time_key: string;
  equity: number;
  benchmark?: number;
}

/** Backtest result returned from API */
export interface BacktestResult {
  strategy: string;
  params: Record<string, number | string>;
  total_return: number;
  annual_return?: number;
  win_rate: number;
  max_drawdown: number;
  sharpe_ratio: number;
  total_trades: number;
  winning_trades: number;
  losing_trades: number;
  profit_factor?: number;
  avg_holding_days?: number;
  trades: BacktestTrade[];
  equity_curve: EquityCurvePoint[];
}

/** Backtest summary for dashboard */
export interface BacktestSummary {
  code: string;
  name: string;
  strategy: string;
  total_return: number;
  win_rate: number;
  max_drawdown: number;
  sharpe_ratio: number;
  run_date: string;
}

/** Backtest progress update (from WebSocket) */
export interface BacktestProgress {
  code: string;
  progress: number;
  detail: string;
  status: 'running' | 'completed' | 'error';
}
