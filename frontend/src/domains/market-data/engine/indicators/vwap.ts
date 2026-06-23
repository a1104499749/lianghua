/**
 * VWAP — Volume Weighted Average Price (成交量加权平均价).
 *
 * VWAP = Σ(price * volume) / Σ(volume)
 *
 * The calculation resets at the start of each trading day. For daily bars
 * and above, VWAP is equivalent to a cumulative running average.
 *
 * Default params: [] — no parameters.
 */

import type { KLineBar } from './types';

/**
 * Determine if two time values belong to the same trading day.
 */
function isSameDay(t1: string | number, t2: string | number): boolean {
  if (typeof t1 === 'string' && typeof t2 === 'string') {
    // "YYYY-MM-DD" or "YYYY-MM-DDTHH:MM:SS"
    const d1 = t1.slice(0, 10);
    const d2 = t2.slice(0, 10);
    return d1 === d2;
  }
  // Numeric timestamps (seconds)
  const d1 = new Date((t1 as number) * 1000);
  const d2 = new Date((t2 as number) * 1000);
  return (
    d1.getFullYear() === d2.getFullYear() &&
    d1.getMonth() === d2.getMonth() &&
    d1.getDate() === d2.getDate()
  );
}

/**
 * Calculate Volume Weighted Average Price (intraday cumulative, resets daily).
 *
 * @param bars - Input K-line data
 * @returns Array of objects with `time`, `value`
 */
export function calcVWAP(bars: KLineBar[]): Array<Record<string, number | string>> {
  const len = bars.length;
  const result: Array<Record<string, number | string>> = new Array(len);

  let cumPV = 0;
  let cumVol = 0;

  for (let i = 0; i < len; i++) {
    const bar = bars[i];
    // Reset at the start of each new day
    if (i > 0 && !isSameDay(bar.time, bars[i - 1].time)) {
      cumPV = 0;
      cumVol = 0;
    }

    const typicalPrice = (bar.high + bar.low + bar.close) / 3;
    cumPV += typicalPrice * bar.volume;
    cumVol += bar.volume;

    const value = cumVol > 0 ? Math.round((cumPV / cumVol) * 10000) / 10000 : NaN;
    result[i] = { time: bar.time, value };
  }

  return result;
}
