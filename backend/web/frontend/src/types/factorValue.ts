/**
 * 因子系统 - 因子值类型
 * 对齐实操规则手册 §1 因子清单
 */

import type { KlineType } from './event';

export type FactorCategory =
  | '价格动量'
  | 'K线形态'
  | '成交量'
  | '波动率'
  | '技术指标'
  | '资金流';

export type FactorId =
  // A. 价格动量
  | 'MA5' | 'MA10' | 'MA20' | 'MA60'
  | 'ROC_5' | 'ROC_20'
  | 'BIAS_5'
  | 'CLOSE_POS_60'
  // B. K线形态
  | 'KLEN' | 'KMID' | 'KUP' | 'KLOW' | 'DOJI'
  // C. 成交量
  | 'VOL_MA5' | 'VOL_MA20'
  | 'VOL_RATIO_5' | 'VOL_RATIO_20'
  | 'VOL_TREND_5_20'
  // D. 波动率
  | 'ATR_14' | 'STD_20' | 'HL_RATIO' | 'MAX_DD_20'
  // E. 技术指标
  | 'RSI_14' | 'MACD_DIF' | 'MACD_DEA' | 'KDJ_K' | 'KDJ_D'
  // F. 资金流（仅日线）
  | 'MAIN_INFLOW_5' | 'MAIN_INFLOW_RATIO_5';

/** 因子元信息 */
export interface FactorMeta {
  factor_id: FactorId;
  category: FactorCategory;
  description: string;
  default_params: Record<string, number | string>;
  depends_on: FactorId[];
}

/** 因子值点 */
export interface FactorValuePoint {
  time_key: string;
  value: number | null;
}

/** 因子值查询响应 */
export interface FactorValuesResponse {
  factor_id: FactorId;
  values: FactorValuePoint[];
  count: number;
}

/** 因子副图配置 */
export interface FactorPaneConfig {
  factor_id: FactorId;
  kline_type: KlineType;
  visible: boolean;
  color: string;
  thresholds?: { high?: number; low?: number };
  show_thresholds: boolean;
}
