/**
 * Shared type definitions for the indicator system.
 *
 * KLineBar is the input type for all calc functions — it uses `time` (not
 * `time_key`) to keep indicator functions independent of the backend data
 * model. Adapters convert between KLineDataPoint and KLineBar at the boundary.
 */

/**
 * Input bar type for all indicator calc functions.
 *
 * Uses `time` (string | number) instead of `time_key` — matching the internal
 * representation used throughout the indicator module.
 */
export interface KLineBar {
  time: string | number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  turnover?: number;
}

/**
 * A single indicator data point with one value.
 */
export interface IndicatorPoint {
  time: string | number;
  value: number;
  color?: string;
}

/**
 * A multi-value indicator result point (one object per bar).
 * Keys are series keys (e.g. 'dif', 'dea', 'histogram') plus 'time'.
 * Used by calc functions — same length as input bars, NaN where unavailable.
 */
export interface MultiValuePoint {
  time: string | number;
  [key: string]: number | string;
}

/**
 * Indicator calculation function signature.
 *
 * Takes KLineBar[] and params, returns array of result objects (same length
 * as input). Each result object contains `time` + one field per output series.
 */
export type IndicatorCalcFn = (
  bars: KLineBar[],
  params: number[],
) => Array<Record<string, number | string>>;

/**
 * A single output series of an indicator.
 */
export interface IndicatorSeriesConfig {
  /** Output field name, e.g. 'ma5', 'dif', 'histogram' */
  key: string;
  /** Display label, e.g. 'MA5', 'DIF' */
  label: string;
  /** Default line/bar color (hex format) */
  color: string;
  /** Series render type — defaults to 'line' */
  type?: 'line' | 'histogram';
}

/**
 * Indicator category: overlay on main chart or independent sub-pane.
 */
export type IndicatorCategory = 'overlay' | 'independent';

/**
 * Complete indicator definition used by the chart engine and UI.
 */
export interface IndicatorDefinition {
  /** Unique uppercase identifier, e.g. 'MA', 'MACD' */
  id: string;
  /** Chinese display name */
  name: string;
  /** 'overlay' = main chart, 'independent' = separate sub-pane */
  category: IndicatorCategory;
  /** Default parameter values */
  defaultParams: number[];
  /** Output series configuration (one per output line) */
  seriesConfig: IndicatorSeriesConfig[];
  /**
   * Calculation function.
   *
   * @param bars   - Input K-line data
   * @param params - Indicator parameters (length matches indicator)
   * @returns Result array, same length as input bars
   */
  calc: IndicatorCalcFn;
}
