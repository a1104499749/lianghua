/**
 * EXPMA — Exponential Moving Average (指数平均线).
 *
 * Calculation is identical to EMA; EXPMA is the traditional naming convention
 * used in Chinese securities software (e.g. Tongdaxin). The output keys are
 * `expma{n}` to distinguish from EMA overlays.
 *
 * Default periods: [12, 50]
 */

import { ema } from './utils';
import type { KLineBar } from './types';

/**
 * Calculate multiple EXPMA lines (same formula as EMA, different naming).
 *
 * @param bars    - Input K-line data
 * @param periods - Array of EXPMA periods (e.g. [12, 50])
 * @returns Array of objects with `time` and `expma{n}` fields
 */
export function calcEXPMA(
  bars: KLineBar[],
  periods: number[],
): Array<Record<string, number | string>> {
  const len = bars.length;
  const closes = bars.map((b) => b.close);

  const expmaLines: Record<number, number[]> = {};
  for (const p of periods) {
    expmaLines[p] = ema(closes, p);
  }

  const result: Array<Record<string, number | string>> = new Array(len);
  for (let i = 0; i < len; i++) {
    const point: Record<string, number | string> = { time: bars[i].time };
    for (const p of periods) {
      point[`expma${p}`] = expmaLines[p][i];
    }
    result[i] = point;
  }

  return result;
}
