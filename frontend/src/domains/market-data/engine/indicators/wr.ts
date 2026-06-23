/**
 * WR — Williams %R (威廉指标).
 *
 * Developed by Larry Williams. Measures overbought/oversold levels.
 *
 * %R = (highest(high, period) - close) / (highest(high, period) - lowest(low, period)) * 100
 *
 * Note: Follows Chinese market convention with positive values (0 ~ 100),
 * where >80 indicates oversold and <20 indicates overbought. The original
 * Williams definition uses negative values (-100 ~ 0).
 *
 * Default params: [14] — period=14.
 */

import { highest, lowest } from './utils';
import type { KLineBar } from './types';

/**
 * Calculate Williams %R indicator.
 *
 * @param bars   - Input K-line data
 * @param params - [period] e.g. [14]
 * @returns Array of objects with `time`, `value` (range: 0 ~ 100)
 */
export function calcWR(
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

  const highs = bars.map((b) => b.high);
  const lows = bars.map((b) => b.low);
  const closes = bars.map((b) => b.close);

  const hh = highest(highs, period);
  const ll = lowest(lows, period);

  for (let i = 0; i < len; i++) {
    if (i < period - 1) {
      result[i] = { time: bars[i].time, value: NaN };
      continue;
    }

    const range = hh[i] - ll[i];
    const wr = range === 0 ? 50 : ((hh[i] - closes[i]) / range) * 100;
    result[i] = { time: bars[i].time, value: Math.round(wr * 10000) / 10000 };
  }

  return result;
}
