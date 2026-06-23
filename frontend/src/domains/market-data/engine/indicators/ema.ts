/**
 * EMA — Exponential Moving Average (指数移动平均线).
 *
 * Calculates multiple EMA lines at once for the given periods.
 * Each period produces an `ema{period}` key in the output.
 *
 * Default periods: [12, 26]
 */

import { ema } from './utils';
import type { KLineBar } from './types';

/**
 * Calculate multiple exponential moving average lines.
 *
 * @param bars    - Input K-line data
 * @param periods - Array of EMA periods (e.g. [12, 26])
 * @returns Array of objects with `time` and `ema{n}` fields
 */
export function calcEMA(
  bars: KLineBar[],
  periods: number[],
): Array<Record<string, number | string>> {
  const len = bars.length;
  const closes = bars.map((b) => b.close);

  const emaLines: Record<number, number[]> = {};
  for (const p of periods) {
    emaLines[p] = ema(closes, p);
  }

  const result: Array<Record<string, number | string>> = new Array(len);
  for (let i = 0; i < len; i++) {
    const point: Record<string, number | string> = { time: bars[i].time };
    for (const p of periods) {
      point[`ema${p}`] = emaLines[p][i];
    }
    result[i] = point;
  }

  return result;
}
