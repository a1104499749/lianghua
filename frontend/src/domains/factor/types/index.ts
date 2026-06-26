/**
 * 因子 领域类型定义
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/factors.py
 */

/** 因子规格（GET /factor/list 元素） */
export interface FactorSpec {
  /** 因子名（如 "rsi_14" / "macd" / "bbands_20"） */
  name: string;
  /** 因子分类（momentum / volatility / volume / trend / ...） */
  category: string;
}

/** 因子列表响应（GET /factor/list） */
export interface FactorListResponse {
  factors: FactorSpec[];
  count: number;
}

/** 因子评价请求（POST /factor/evaluate） */
export interface FactorEvaluateRequest {
  /** 股票代码，e.g. "SH.600000" */
  code: string;
  /** K 线周期，e.g. "K_DAY" / "K_5M" */
  kline_type?: string;
  /** 因子名 */
  factor: string;
  /** 向前收益天数，默认 5 */
  forward_days?: number;
  /** 是否计算衰减，默认 true */
  include_decay?: boolean;
}

/** 分层回测记录 */
export interface LayeredRecord {
  [key: string]: number;
}

/** 衰减记录 */
export interface DecayRecord {
  [key: string]: number;
}

/** 因子评价结果（POST /factor/evaluate） */
export interface FactorEvaluationResult {
  code: string;
  factor: string;
  forward_days: number;
  /** IC（信息系数） */
  ic: number;
  /** IR（信息比率） */
  ir: number;
  /** 衰减分析（include_decay=true 时存在） */
  decay?: DecayRecord[];
  /** 分层回测结果 */
  layered?: LayeredRecord[];
}

/** 批量因子评价请求（POST /factor/full_evaluation） */
export interface FactorFullEvaluationRequest {
  code: string;
  kline_type?: string;
  /** 因子名列表 */
  factors: string[];
}

/** 单因子批量评价结果项 */
export interface FactorEvaluationItem {
  factor: string;
  ic: number;
  ir: number;
}

/** 批量因子评价响应（POST /factor/full_evaluation） */
export interface FactorFullEvaluationResponse {
  results: FactorEvaluationItem[];
  count: number;
}

/** 最优因子请求（POST /factor/best） */
export interface BestFactorsRequest {
  code: string;
  kline_type?: string;
  /** 返回前 N 个，默认 5 */
  top_n?: number;
}

/** 最优因子项 */
export interface BestFactorItem {
  factor: string;
  ic: number;
  ir: number;
}

/** 最优因子响应（POST /factor/best） */
export interface BestFactorsResponse {
  best: BestFactorItem[];
}

/** LLM 因子命名请求（POST /factor/name，Phase 7） */
export interface FactorNameRequest {
  /** 因子名（如 "rsi_14"） */
  factor: string;
  /** 可选股票代码，用于拉 K 线取近期值辅助命名 */
  code?: string;
  /** K 线周期，默认 "K_DAY" */
  kline_type?: string;
}

/** LLM 因子命名响应（POST /factor/name） */
export interface FactorNameResponse {
  /** 原因子名 */
  factor: string;
  /** LLM 生成名称（不可用时回退到原因子名） */
  name: string;
  /** LLM 服务是否可用 */
  llm_available: boolean;
  /** 名称来源："llm" | "fallback" */
  source: 'llm' | 'fallback';
}

/** 因子相关性矩阵（POST /signals/correlation） */
export interface FactorCorrelationResult {
  factors: string[];
  /** 相关性矩阵（二维数组，取值范围[-1, 1]） */
  correlation_matrix: number[][];
  code?: string;
  kline_type?: string;
}
