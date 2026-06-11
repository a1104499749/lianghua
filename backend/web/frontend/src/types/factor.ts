/**
 * Factor analysis types.
 */

/** Factor category */
export type FactorCategory = 'technical' | 'fundamental';

/** Factor definition */
export interface FactorInfo {
  id: string;
  name: string;
  category: FactorCategory;
  description: string;
  params?: Record<string, number>;
}

/** Factor value data point */
export interface FactorValuePoint {
  time: string;
  value: number;
}

/** IC analysis result */
export interface ICAnalysisResult {
  factor_id: string;
  ic_series: { date: string; ic: number }[];
  ic_mean: number;
  ic_std: number;
  ic_ir: number; // IC information ratio
  ic_positive_ratio: number;
}

/** Layer backtest result */
export interface LayerBacktestResult {
  factor_id: string;
  n_groups: number;
  groups: LayerGroup[];
  long_short_return: number;
  monotonicity: number;
}

/** Single layer group in backtest */
export interface LayerGroup {
  group_id: number;
  annual_return: number;
  max_drawdown: number;
  sharpe: number;
  cumulative_returns: { date: string; return: number }[];
}

/** Factor decay analysis result */
export interface FactorDecayResult {
  factor_id: string;
  max_days: number;
  ic_by_day: { days: number; ic: number }[];
  half_life: number;
}

/** Multi-factor stock picker config */
export interface StockPickerConfig {
  factors: { factor_id: string; weight: number }[];
  n_stocks: number;
  weight_mode: 'equal' | 'ic_weighted';
}

/** Stock pick result */
export interface StockPickResult {
  code: string;
  name: string;
  score: number;
  factor_values: Record<string, number>;
}

/** Stock picker response */
export interface StockPickerResponse {
  picks: StockPickResult[];
  run_date: string;
  config: StockPickerConfig;
}

/** Factor calculate request */
export interface FactorCalcRequest {
  factor_id: string;
  codes?: string[];
  start_date?: string;
  end_date?: string;
}
