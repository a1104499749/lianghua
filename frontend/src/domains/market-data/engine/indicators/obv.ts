/**
 * OBV — On Balance Volume (能量潮).
 *
 * Developed by Joseph Granville. OBV is a cumulative indicator that uses
 * volume flow to predict changes in stock price.
 *
 * If close > prevClose: OBV += volume
 * If close < prevClose: OBV -= volume
 * If close == prevClose: OBV unchanged
 *
 * Default params: [] — no parameters.
 */

import type { KLineBar } from './types';

/**
 * Calculate On Balance Volume.
 *
 * @param bars - Input K-line data
 * @returns Array of objects with `time`, `value`
 */
export function calcOBV(bars: KLineBar[]): Array<Record<string, number | string>> {
  const len = bars.length;
  const result: Array<Record<string, number | string>> = new Array(len);

  if (len === 0) return result;

  // First bar: OBV starts at 0 or volume? Different conventions exist.
  // TA-Lib starts from 0 for the first bar. We follow that convention.
  let obv = 0;
  result[0] = { time: bars[0].time, value: 0 };

  for (let i = 1; i < len; i++) {
    if (bars[i].close > bars[i - 1].close) {
      obv += bars[i].volume;
    } else if (bars[i].close < bars[i - 1].close) {
      obv -= bars[i].volume;
    }
    // else: unchanged

    result[i] = { time: bars[i].time, value: Math.round(obv * 10000) / 10000 };
  }

  return result;
}
