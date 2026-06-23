/**
 * ATR — Average True Range (平均真实波幅).
 *
 * Developed by J. Welles Wilder. Measures market volatility.
 *
 * TR = max(high - low, |high - prevClose|, |low - prevClose|)
 * ATR = EMA(TR, period) using Wilder's smoothing (alpha = 1/period)
 *
 * Default params: [14] — period=14.
 */

import { trueRange, wilderSmooth } from './utils';
import type { KLineBar } from './types';

/**
 * Calculate ATR indicator using Wilder's smoothing.
 *
 * @param bars   - Input K-line data
 * @param params - [period] e.g. [14]
 * @returns Array of objects with `time`, `value`
 */
export function calcATR(
  bars: KLineBar[],
  params: number[],
): Array<Record<string, number | string>> {
  const period = params[0] ?? 14;

  const len = bars.length;
  const result: Array<Record<string, number | string>> = new Array(len);

  if (len === 0) return result;

  const highs = bars.map((b) => b.high);
  const lows = bars.map((b) => b.low);
  const closes = bars.map((b) => b.close);

  const tr = trueRange(highs, lows, closes);

  if (len < period) {
    for (let i = 0; i < len; i++) {
      result[i] = { time: bars[i].time, value: NaN };
    }
    return result;
  }

  // Wilder's smoothing of TR
  const atrArr = wilderSmooth(tr, period);

  // Build result
  for (let i = 0; i < len; i++) {
    result[i] = { time: bars[i].time, value: atrArr[i] };
  }

  return result;
}
