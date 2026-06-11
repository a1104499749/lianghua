/**
 * Strategy analysis types.
 * Used by strategyService and StrategyAnalysisPanel feature.
 */

export interface StrategyInfo {
  id: string;
  name: string;
  description: string;
  category: 'trend' | 'mean_reversion' | 'momentum' | 'arbitrage' | 'ml' | 'custom';
  params: Record<string, any>;
  performance?: StrategyPerformance;
}

export interface StrategyPerformance {
  annual_return: number;
  sharpe_ratio: number;
  max_drawdown: number;
  win_rate: number;
  total_trades: number;
  period: string; // 回测期间
}

export interface StrategyAnalysisResult {
  strategy_id: string;
  stock_code: string;
  signals: StrategySignal[];
  metrics: Record<string, number>;
  generated_at: string;
}

export interface StrategySignal {
  date: string;
  type: 'buy' | 'sell' | 'hold';
  price: number;
  reason?: string;
}
