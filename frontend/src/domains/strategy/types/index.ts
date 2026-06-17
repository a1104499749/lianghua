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
