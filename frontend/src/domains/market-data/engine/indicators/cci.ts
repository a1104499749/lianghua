/**
 * CCI — Commodity Channel Index (顺势指标).
 *
 * Developed by Donald Lambert. Measures deviation of price from its
 * statistical average.
 *
 * TP = (high + low + close) / 3  (Typical Price)
 * SMA_TP = SMA(TP, period)
 * MD = SMA(|TP - SMA_TP|, period)  (Mean Deviation)
 * CCI = (TP - SMA_TP) / (0.015 * MD)
 *
 * Default params: [14] — period=14.
 */

import { sma } from './utils';
import type { KLineBar } from './types';

/**
 * Calculate CCI (Commodity Channel Index).
 *
 * @param bars   - Input K-line data
 * @param params - [period] e.g. [14]
 * @returns Array of objects with `time`, `value`
 */
export function calcCCI(
  bars: KLineBar[],
  params: number[],
): Array<Record<string, number | string>> {
  const period = params[0] ?? 14;

  const len = bars.length;
  const result: Array<Record<string, number | string>> = new Array(len);

  if (len < period) {
    for (let i = 0; i < len; i++) {
      result[i] = { time: bars[i].time, value: NaN };
    }
    return result;
  }

  // Compute typical price
  const tp: number[] = new Array(len);
  for (let i = 0; i < len; i++) {
    tp[i] = (bars[i].high + bars[i].low + bars[i].close) / 3;
  }

  const smaTP = sma(tp, period);

  // Compute mean deviation (MD) = SMA(|TP - SMA_TP|, period)
  const md: number[] = new Array(len).fill(NaN);
  for (let i = period - 1; i < len; i++) {
    let sumDev = 0;
    for (let j = i - period + 1; j <= i; j++) {
      sumDev += Math.abs(tp[j] - smaTP[i]);
    }
    md[i] = sumDev / period;
  }

  // Compute CCI
  for (let i = 0; i < len; i++) {
    if (i < period - 1) {
      result[i] = { time: bars[i].time, value: NaN };
      continue;
    }

    const denom = 0.015 * md[i];
    const cci = denom === 0 ? 0 : (tp[i] - smaTP[i]) / denom;
    result[i] = { time: bars[i].time, value: Math.round(cci * 10000) / 10000 };
  }

  return result;
}
