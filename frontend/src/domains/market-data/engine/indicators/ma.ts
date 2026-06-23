/**
 * MA — Simple Moving Average (移动平均线).
 *
 * Calculates multiple SMA lines at once for the given periods.
 * Each period produces an `ma{period}` key in the output.
 *
 * Default periods: [5, 10, 20, 60]
 */

import { sma } from './utils';
import type { KLineBar } from './types';

/**
 * Calculate multiple moving average lines.
 *
 * @param bars    - Input K-line data
 * @param periods - Array of SMA periods (e.g. [5, 10, 20, 60])
 * @returns Array of objects with `time` and `ma{n}` fields
 */
export function calcMA(
  bars: KLineBar[],
  periods: number[],
): Array<Record<string, number | string>> {
  const len = bars.length;
  const closes = bars.map((b) => b.close);

  // Pre-compute each period's SMA
  const maLines: Record<number, number[]> = {};
  for (const p of periods) {
    maLines[p] = sma(closes, p);
  }

  const result: Array<Record<string, number | string>> = new Array(len);
  for (let i = 0; i < len; i++) {
    const point: Record<string, number | string> = { time: bars[i].time };
    for (const p of periods) {
      point[`ma${p}`] = maLines[p][i];
    }
    result[i] = point;
  }

  return result;
}
