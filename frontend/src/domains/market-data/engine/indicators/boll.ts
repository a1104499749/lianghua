/**
 * BOLL — Bollinger Bands (布林带).
 *
 * Upper = SMA(close, period) + stdDev(close, period) * k
 * Middle = SMA(close, period)
 * Lower = SMA(close, period) - stdDev(close, period) * k
 *
 * Default params: [20, 2] — 20-period SMA, 2 standard deviations.
 */

import { sma, stdDev } from './utils';
import type { KLineBar } from './types';

/**
 * Calculate Bollinger Bands.
 *
 * @param bars   - Input K-line data
 * @param params - [period, stdDevMultiplier] e.g. [20, 2]
 * @returns Array of objects with `time`, `upper`, `middle`, `lower`
 */
export function calcBOLL(
  bars: KLineBar[],
  params: number[],
): Array<Record<string, number | string>> {
  const period = params[0] ?? 20;
  const stdMult = params[1] ?? 2;

  const len = bars.length;
  const closes = bars.map((b) => b.close);

  const middle = sma(closes, period);
  const sd = stdDev(closes, period);

  const result: Array<Record<string, number | string>> = new Array(len);
  for (let i = 0; i < len; i++) {
    const mid = middle[i];
    const s = sd[i];
    result[i] = {
      time: bars[i].time,
      upper: Number.isNaN(mid) ? NaN : Math.round((mid + s * stdMult) * 10000) / 10000,
      middle: mid,
      lower: Number.isNaN(mid) ? NaN : Math.round((mid - s * stdMult) * 10000) / 10000,
    };
  }

  return result;
}
