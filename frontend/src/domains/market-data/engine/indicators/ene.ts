/**
 * ENE — Envelope (轨道线).
 *
 * Upper = MA(close, n) * (1 + m1 / 100)
 * Middle = MA(close, n)
 * Lower = MA(close, n) * (1 - m2 / 100)
 *
 * Default params: [6, 24, 6] — n=6, m1=24, m2=6.
 *
 * Note: Some platforms use m1=m2 (symmetric envelope). The default here
 * follows the traditional Chinese market convention where m1 != m2.
 */

import { sma } from './utils';
import type { KLineBar } from './types';

/**
 * Calculate ENE (Envelope) indicator.
 *
 * @param bars   - Input K-line data
 * @param params - [n, m1, m2] e.g. [6, 24, 6]
 * @returns Array of objects with `time`, `upper`, `middle`, `lower`
 */
export function calcENE(
  bars: KLineBar[],
  params: number[],
): Array<Record<string, number | string>> {
  const n = params[0] ?? 6;
  const m1 = params[1] ?? 24;
  const m2 = params[2] ?? 6;

  const len = bars.length;
  const closes = bars.map((b) => b.close);
  const middle = sma(closes, n);

  const result: Array<Record<string, number | string>> = new Array(len);
  for (let i = 0; i < len; i++) {
    const mid = middle[i];
    result[i] = {
      time: bars[i].time,
      upper: Number.isNaN(mid) ? NaN : Math.round(mid * (1 + m1 / 100) * 10000) / 10000,
      middle: mid,
      lower: Number.isNaN(mid) ? NaN : Math.round(mid * (1 - m2 / 100) * 10000) / 10000,
    };
  }

  return result;
}
