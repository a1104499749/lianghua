/**
 * ROC — Rate of Change (变动率指标).
 *
 * ROC = (close - close[n periods ago]) / close[n periods ago] * 100
 * ROCMA = SMA(ROC, m)
 *
 * Default params: [12, 6] — n=12, m=6.
 */

import { sma } from './utils';
import type { KLineBar } from './types';

/**
 * Calculate ROC (Rate of Change) indicator.
 *
 * @param bars   - Input K-line data
 * @param params - [n, m] e.g. [12, 6]
 * @returns Array of objects with `time`, `roc`, `rocma`
 */
export function calcROC(
  bars: KLineBar[],
  params: number[],
): Array<Record<string, number | string>> {
  const n = params[0] ?? 12;
  const m = params[1] ?? 6;

  const len = bars.length;
  const result: Array<Record<string, number | string>> = new Array(len);

  if (len <= n) {
    for (let i = 0; i < len; i++) {
      result[i] = { time: bars[i].time, roc: NaN, rocma: NaN };
    }
    return result;
  }

  const closes = bars.map((b) => b.close);

  // Compute ROC
  const roc: number[] = new Array(len).fill(NaN);
  for (let i = n; i < len; i++) {
    const prevClose = closes[i - n];
    if (prevClose === 0) {
      roc[i] = NaN;
    } else {
      roc[i] = Math.round(((closes[i] - prevClose) / prevClose) * 100 * 10000) / 10000;
    }
  }

  // Compute ROCMA = SMA(ROC, m)
  const rocma: number[] = new Array(len).fill(NaN);
  if (len > n + m - 1) {
    const validRoc = roc.slice(n);
    const rocmaValid = sma(validRoc, m);
    for (let i = 0; i < rocmaValid.length; i++) {
      rocma[n + i] = rocmaValid[i];
    }
  }

  // Build result
  for (let i = 0; i < len; i++) {
    result[i] = {
      time: bars[i].time,
      roc: roc[i],
      rocma: rocma[i],
    };
  }

  return result;
}
