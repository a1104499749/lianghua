/**
 * Technical indicator types.
 */

/** Indicator type classification */
export type IndicatorType = 'overlay' | 'independent';

/** Single indicator parameter definition */
export interface IndicatorParamDef {
  name: string;
  default: number;
  label: string;
  min?: number;
  max?: number;
  step?: number;
}

/** Indicator definition (registry entry) */
export interface IndicatorDefinition {
  id: string;
  name: string;
  type: IndicatorType;
  params: IndicatorParamDef[];
  description?: string;
  calculate: (data: KLineCalcInput[], params: Record<string, number>) => IndicatorCalcResult;
}

/** Input data for indicator calculations */
export interface KLineCalcInput {
  time_key: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

/** Simple series result: array of {time_key, value} — matches backend */
export interface SimpleIndicatorPoint {
  time_key: string;
  value: number;
}

/** Multi-series result (e.g. BOLL upper/lower/middle) */
export interface MultiIndicatorSeries {
  [seriesName: string]: SimpleIndicatorPoint[];
}

/** Combined calculation result type */
export type IndicatorCalcResult = SimpleIndicatorPoint[] | MultiIndicatorSeries;

/** Indicator parameter values for a specific indicator instance */
export interface IndicatorParams {
  [indicatorId: string]: Record<string, number>;
}

/** Indicator selection state */
export interface IndicatorSelection {
  overlay: string[];
  independent: string[];
}

/** Default indicator parameters matching AppState */
export const DEFAULT_INDICATOR_PARAMS: IndicatorParams = {
  MA: { p1: 5, p2: 10, p3: 20, p4: 60 },
  EMA: { p1: 12, p2: 26 },
  MACD: { fast: 12, slow: 26, signal: 9 },
  RSI: { period: 14 },
  KDJ: { period: 9, k_smooth: 3, d_smooth: 3 },
  BOLL: { period: 20, std_dev: 2 },
  SAR: { af_start: 0.02, af_step: 0.02, af_max: 0.2 },
  VWAP: {},
  ENE: { short: 6, long: 24, k: 6 },
  EXPMA: { p1: 12, p2: 50 },
  ATR: { period: 14 },
  OBV: {},
  WR: { period: 14 },
  CCI: { period: 14 },
  DMI: { period: 14, smooth: 14 },
  BIAS: { p1: 6, p2: 12, p3: 24 },
  TRIX: { period: 14, signal: 20 },
  DMA: { short: 10, long: 50, signal: 10 },
  ROC: { period: 12, signal: 6 },
};

/** Default indicator selection */
export const DEFAULT_INDICATOR_SELECTION: IndicatorSelection = {
  overlay: ['MA'],
  independent: ['MACD'],
};

/** Normalized indicator data point for rendering */
export interface NormalizedIndicatorPoint {
  time: string;
  values: Record<string, number>;
}

/** Indicator render configuration */
export interface IndicatorRenderConfig {
  indicatorId: string;
  colors: string[];
  lineWidth?: number;
  lineStyle?: 'solid' | 'dashed' | 'dotted';
}
