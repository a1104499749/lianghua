/**
 * Statistics analysis types.
 * P0-P3完整统计类型定义
 * 纯净版 - 无兼容性代码，仅使用新字段名
 */
import type { GranularityType, TimeRangePreset } from './common';

/**
 * 统计请求参数
 */
export interface StatsParams {
  granularity?: GranularityType;
  range?: TimeRangePreset;
  start_date?: string;
  end_date?: string;
}

/**
 * P0: 价格统计
 */
export interface PriceStats {
  current_price: number;
  avg_price: number;
  max_price: number;
  min_price: number;
  price_std: number;
  price_median: number;
  price_range: number;
  range_return: number;
  price_skew: number;
  price_kurtosis: number;
}

/**
 * P0: 成交量统计
 */
export interface VolumeStats {
  total_volume: number;
  avg_volume: number;
  max_volume: number;
  min_volume: number;
  latest_volume: number;
  volume_ratio: number;
  volume_ma5: number;
  volume_ma10: number;
  volume_ma20: number;
}

/**
 * P0: 涨跌统计
 */
export interface ChangeStats {
  avg_change_rate: number;
  max_change_up: number;
  max_change_down: number;
  up_days: number;
  down_days: number;
  flat_days: number;
  win_rate: number;
  limit_up_days: number;
  limit_down_days: number;
}

/**
 * P0: 换手率统计
 */
export interface TurnoverStats {
  avg_turnover_rate: number;
  max_turnover_rate: number;
  min_turnover_rate: number;
  turnover_std: number;
  high_turnover_days: number;
  low_turnover_days: number;
}

/**
 * P1: 量价相关统计
 */
export interface PriceVolumeCorrelation {
  correlation_coefficient: number;
  correlation_strength: string;
  divergence_count: number;
  spike_15x: number;
  spike_2x: number;
  spike_3x: number;
  spike_5x: number;
  price_up_volume_up: number;
  price_up_volume_down: number;
  price_down_volume_up: number;
  price_down_volume_down: number;
  volume_trend: string;
}

/**
 * P1: 资金流统计
 */
export interface CapitalFlowStats {
  total_net_inflow: number;
  super_net_inflow: number;
  big_net_inflow: number;
  mid_net_inflow: number;
  sml_net_inflow: number;
  net_inflow_days: number;
  net_outflow_days: number;
  capital_flow_strength: string;
}

/**
 * P1: 风险指标
 */
export interface RiskMetrics {
  sharpe_ratio: number;
  max_drawdown: number;
  annual_volatility: number;
  profit_loss_ratio: number;
}

/**
 * P2: 支撑压力位
 */
export interface SupportResistanceLevel {
  price: number;
  volume: number;
  count: number;
}

export interface SupportResistanceStats {
  current_price: number;
  resistance_levels: SupportResistanceLevel[];
  support_levels: SupportResistanceLevel[];
  pivot_highs: number[];
  pivot_lows: number[];
  ma20: number;
  ma60: number;
  price_range: {
    min: number;
    max: number;
  };
}

/**
 * P2: 放量回测结果
 */
export interface VolumeSpikeBacktestResult {
  multiplier: number;
  hold_period: number;
  sample_count: number;
  win_rate: number;
  avg_return: number;
  max_return: number;
  min_return: number;
  profit_loss_ratio: number;
}

export interface VolumeSpikeBacktest {
  sample_count: number;
  backtest_results: VolumeSpikeBacktestResult[];
}

/**
 * P3: 分钟线分层统计
 */
export interface IntradayDailyStats {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  bar_count: number;
  morning_volume_pct: number;
  afternoon_volume_pct: number;
  daily_volatility: number;
}

export interface IntradayYearlyStats {
  year: number;
  trading_days: number;
  total_bars: number;
  avg_daily_volatility: number;
  avg_morning_volume_pct: number;
}

export interface IntradayAggregatedStats {
  total_trading_days: number;
  total_bars: number;
  compression_ratio: string;
  avg_bars_per_day: number;
  price_stats: PriceStats;
  volume_stats: VolumeStats;
  change_stats: ChangeStats;
  intraday_features: {
    avg_morning_volume_pct: number;
    avg_afternoon_volume_pct: number;
    avg_daily_volatility: number;
    high_volatility_days: number;
  };
}

export interface IntradayLayeredStats {
  layer1_daily: IntradayDailyStats[];
  layer2_yearly: IntradayYearlyStats[];
  layer3_aggregated: IntradayAggregatedStats;
}

/**
 * 完整统计响应
 * 纯净版 - 无兼容性字段
 */
export interface StatsResponse {
  code: string;
  kline_type: string;
  period: {
    start: string;
    end: string;
  };
  count: number;

  // P0基础统计
  price_stats: PriceStats;
  volume_stats: VolumeStats;
  change_stats: ChangeStats;
  turnover_stats: TurnoverStats;

  // P1进阶统计
  price_volume_correlation: PriceVolumeCorrelation;
  capital_flow_stats: CapitalFlowStats;
  risk_metrics: RiskMetrics;

  // P2统计（独立API调用）
  support_resistance?: SupportResistanceStats;
  volume_spike_backtest?: VolumeSpikeBacktest;

  // P3统计（独立API调用）
  intraday_layered?: IntradayLayeredStats;
}

/**
 * 图表分布数据点
 */
export interface DistributionPoint {
  label: string;
  value: number;
  count?: number;
}

/**
 * 图表注释
 */
export interface Annotation {
  id: string;
  code: string;
  time: string;
  content: string;
  type: 'note' | 'signal' | 'warning';
  created_at: string;
}

export interface CreateAnnotationRequest {
  code: string;
  time: string;
  content: string;
  type: 'note' | 'signal' | 'warning';
}
