/**
 * 因子系统 - 评测（胜率/收益）类型
 * 对齐实操规则手册 §4 评测规则
 */

import type { KlineType, EventFeatureId } from './event';

/** 单持有期评测详情 */
export interface HoldPeriodEvaluation {
  hold_period: number;
  sample_size: number;
  win_count: number;
  win_rate: number;        // 0~100, 百分比
  avg_return: number;      // 百分比
  median_return: number;
  max_return: number;
  min_return: number;
  profit_loss_ratio: number;
  sample_insufficient: boolean;
}

/** 单个 (sub_type, params_hash) 下的所有持有期评测 */
export interface EventEvaluationRow {
  feature_id: EventFeatureId;
  sub_type: string;
  params_hash: string;
  evaluations: Record<string, HoldPeriodEvaluation>;  // key = hold_period string
}

/** 评测查询参数 */
export interface ListEvaluationsParams {
  code: string;
  kline_type?: KlineType;
  feature_id?: EventFeatureId;
}

export interface ListEvaluationsResponse {
  code: string;
  feature_id?: EventFeatureId;
  subtypes: EventEvaluationRow[];
  count: number;
}

/** 评测矩阵（用于 EvaluationPanel 展示） */
export interface EvaluationMatrixCell {
  hold_period: number;
  sample_size: number;
  win_rate: number | null;       // null 表示样本不足
  avg_return: number | null;
  is_insufficient: boolean;
}

export interface EvaluationMatrixRow {
  feature_id: EventFeatureId;
  sub_type: string;
  name_zh: string;
  cells: EvaluationMatrixCell[];
}

export interface EvaluationMatrix {
  code: string;
  kline_type: KlineType;
  hold_periods: number[];        // 列：持有期
  rows: EvaluationMatrixRow[];
}

/** 评测排序方式 */
export type EvaluationSortBy = 'win_rate' | 'sample_size' | 'avg_return';

/** 评测方向过滤 */
export type EvaluationDirectionFilter = 'all' | 'long' | 'short';
