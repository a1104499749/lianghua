/**
 * 回测 领域类型定义
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/backtests.py
 */

/** 成交模式 */
export type ExecutionMode = 'T+1' | 'T+0';

/** 单次回测请求（POST /backtest/run） */
export interface RunBacktestRequest {
  /** 股票代码 */
  code: string;
  /** 策略名，默认 "ma_cross" */
  strategy: string;
  /** K 线周期，默认 "K_DAY" */
  kline_type?: string;
  /** 策略参数 */
  params?: Record<string, number | string | boolean>;
  /** 初始资金，默认 1_000_000 */
  initial_capital?: number;
  /** 成交模式（None 时按 kline_type 自动选择） */
  execution?: ExecutionMode | null;
}

/** PnL 报告片段 */
export interface PnlReport {
  [key: string]: unknown;
}

/** 基准对比结果 */
export interface BenchmarkResult {
  [key: string]: unknown;
}

/** 回测指标集合 */
export interface BacktestMetrics {
  [key: string]: number;
}

/** 单次回测响应（POST /backtest/run） */
export interface RunBacktestResponse {
  strategy: string;
  code: string;
  kline_type: string;
  execution_mode: ExecutionMode;
  total_return: number;
  sharpe: number;
  max_drawdown: number;
  win_rate: number;
  total_trades: number;
  metrics: BacktestMetrics;
  pnl_report: PnlReport;
  benchmark?: BenchmarkResult;
}

/** 多策略对比中的单策略规格 */
export interface StrategySpecItem {
  /** 策略名 */
  strategy: string;
  /** 策略参数 */
  params?: Record<string, number | string | boolean>;
}

/** 多策略对比请求（POST /backtest/multi） */
export interface MultiStrategyRequest {
  code: string;
  kline_type?: string;
  /** 多个策略规格 */
  strategies: StrategySpecItem[];
  initial_capital?: number;
  execution?: ExecutionMode | null;
}

/** 多策略对比响应（POST /backtest/multi）
 *
 * 后端 to_json_safe(result) 直接返回结果对象
 */
export interface MultiStrategyResponse {
  [key: string]: unknown;
}
