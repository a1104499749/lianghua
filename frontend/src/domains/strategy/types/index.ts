/**
 * 策略 领域类型定义
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/strategies.py
 */

/** 策略参数规格 */
export interface StrategyParamSpec {
  /** 参数名 */
  name: string;
  /** 参数类型 */
  type: 'int' | 'float' | 'str' | 'bool';
  /** 默认值 */
  default: number | string | boolean;
  /** 描述 */
  description?: string;
}

/** 策略规格（GET /strategy/list 元素） */
export interface StrategySpec {
  /** 策略名（如 "ma_cross" / "rsi_reversal"） */
  name: string;
  /** 策略描述 */
  description?: string;
  /** 参数规格 */
  params?: StrategyParamSpec[];
}

/** 策略列表响应（GET /strategy/list） */
export interface StrategyListResponse {
  strategies: StrategySpec[];
  count: number;
}

/** 信号生成请求（POST /strategy/signals） */
export interface GenerateSignalsRequest {
  /** 股票代码 */
  code: string;
  /** 策略名，默认 "ma_cross" */
  strategy: string;
  /** K 线周期，默认 "K_DAY" */
  kline_type?: string;
  /** 策略参数 */
  params?: Record<string, number | string | boolean>;
}

/** 信号生成响应（POST /strategy/signals）
 *
 * 后端返回 signals 为 {date_str: 1|0|-1, ...} 的字典
 */
export interface GenerateSignalsResponse {
  code: string;
  strategy: string;
  signals: Record<string, number>;
}

/** 策略回测请求（POST /strategy/backtest） */
export interface StrategyBacktestRequest {
  code: string;
  strategy: string;
  kline_type?: string;
  params?: Record<string, number | string | boolean>;
  /** 初始资金，默认 1_000_000 */
  initial_capital?: number;
}

/** 策略回测响应（POST /strategy/backtest）
 *
 * 后端 to_json_safe(result) 直接返回回测结果对象
 */
export interface StrategyBacktestResponse {
  [key: string]: unknown;
}

// ────────── 因子评分（signal API，v3.0 K 线中枢）──────────

/** 因子评分方向 */
export type FactorScoreDirection = 'buy' | 'sell' | 'neutral';

/** 单根 K 线的因子评分 */
export interface FactorScorePoint {
  /** 时间键（与 K 线 time_key 对齐） */
  time_key: string;
  /** 评分 -10 ~ +10 */
  score: number;
  /** 方向 */
  direction: FactorScoreDirection;
}

/** 最新评分详情（含因子统计） */
export interface LatestFactorScore extends FactorScorePoint {
  /** 参与评分的因子数量 */
  factor_count: number;
  /** 看多因子数量 */
  positive_count: number;
  /** 看空因子数量 */
  negative_count: number;
}

/** 因子评分响应（GET /signal/score/{code}） */
export interface FactorScoreResponse {
  code: string;
  kline_type: string;
  /** 最新评分 */
  latest_score: LatestFactorScore;
  /** 最近 60 根 K 线评分历史 */
  score_history: FactorScorePoint[];
}

/** 批量因子评分响应（POST /signal/score/batch） */
export interface BatchFactorScoreResponse {
  results: FactorScoreResponse[];
  count: number;
}

/** 批量因子评分请求（POST /signal/score/batch） */
export interface BatchFactorScoreRequest {
  /** 股票代码列表 */
  codes: string[];
  /** K 线周期，默认 "K_DAY" */
  period?: string;
}

/** 信号扫描请求（POST /signal/scan） */
export interface ScanSignalsRequest {
  /** 股票代码 */
  code: string;
  /** K 线周期，默认 "K_DAY" */
  kline_type?: string;
  /** 规则 ID 列表（可选，未传则使用全部规则） */
  rule_ids?: string[];
}

/** 因子相关性分析请求（POST /signal/correlation） */
export interface CorrelationRequest {
  /** 股票代码 */
  code: string;
  /** K 线周期，默认 "K_DAY" */
  kline_type?: string;
  /** 因子名列表（可选） */
  factor_names?: string[];
  /** 相关性阈值，默认 0.5 */
  threshold?: number;
}
