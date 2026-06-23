/**
 * BIAS — Bias Rate (乖离率).
 *
 * Measures the percentage deviation of price from its moving average.
 *
 * BIAS(n) = (close - MA(close, n)) / MA(close, n) * 100
 *
 * Default params: [6, 12, 24] — multiple periods.
 */

import { sma } from './utils';
import type { KLineBar } from './types';

/**
 * Calculate BIAS (Bias Rate) for multiple periods.
 *
 * @param bars    - Input K-line data
 * @param periods - Array of MA periods (e.g. [6, 12, 24])
 * @returns Array of objects with `time` and `bias{n}` fields
 */
export function calcBIAS(
  bars: KLineBar[],
  periods: number[],
): Array<Record<string, number | string>> {
  const len = bars.length;
  const closes = bars.map((b) => b.close);

  const maLines: Record<number, number[]> = {};
  for (const p of periods) {
    maLines[p] = sma(closes, p);
  }

  const result: Array<Record<string, number | string>> = new Array(len);
  for (let i = 0; i < len; i++) {
    const point: Record<string, number | string> = { time: bars[i].time };
    for (const p of periods) {
      const maVal = maLines[p][i];
      if (Number.isNaN(maVal) || maVal === 0) {
        point[`bias${p}`] = NaN;
      } else {
        point[`bias${p}`] =
          Math.round(((closes[i] - maVal) / maVal) * 100 * 10000) / 10000;
      }
    }
    result[i] = point;
  }

  return result;
}
