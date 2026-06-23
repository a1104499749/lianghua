/**
 * MACD — Moving Average Convergence Divergence (指数平滑异同移动平均线).
 *
 * DIF = EMA(close, fast) - EMA(close, slow)
 * DEA = EMA(DIF, signal)
 * Histogram = (DIF - DEA) * 2
 *
 * Note: The histogram is multiplied by 2 to match Chinese market convention
 * (Tongdaxin / Oriental Wealth style).
 *
 * Default params: [12, 26, 9] — fast=12, slow=26, signal=9.
 */

import { ema } from './utils';
import type { KLineBar } from './types';

/**
 * Calculate MACD indicator.
 *
 * @param bars   - Input K-line data
 * @param params - [fast, slow, signal] e.g. [12, 26, 9]
 * @returns Array of objects with `time`, `dif`, `dea`, `histogram`
 */
export function calcMACD(
  bars: KLineBar[],
  params: number[],
): Array<Record<string, number | string>> {
  const fast = params[0] ?? 12;
  const slow = params[1] ?? 26;
  const signal = params[2] ?? 9;

  const len = bars.length;
  const closes = bars.map((b) => b.close);

  const emaFast = ema(closes, fast);
  const emaSlow = ema(closes, slow);

  // Compute DIF
  const dif: number[] = new Array(len).fill(NaN);
  const maxPeriod = Math.max(fast, slow);
  for (let i = maxPeriod - 1; i < len; i++) {
    dif[i] = Math.round((emaFast[i] - emaSlow[i]) * 10000) / 10000;
  }

  // Compute DEA = EMA(DIF, signal). We need to seed the EMA properly.
  // Extract valid DIF values and compute EMA over them
  const dea: number[] = new Array(len).fill(NaN);
  if (len >= maxPeriod + signal - 1) {
    const validDifStart = maxPeriod - 1;
    const validDif = dif.slice(validDifStart);
    const deaOnValid = ema(validDif, signal);
    for (let i = 0; i < deaOnValid.length; i++) {
      dea[validDifStart + i] = deaOnValid[i];
    }
  }

  // Compute histogram = (DIF - DEA) * 2
  const result: Array<Record<string, number | string>> = new Array(len);
  for (let i = 0; i < len; i++) {
    const d = dif[i];
    const deaVal = dea[i];
    const hist =
      Number.isNaN(d) || Number.isNaN(deaVal)
        ? NaN
        : Math.round((d - deaVal) * 2 * 10000) / 10000;
    result[i] = {
      time: bars[i].time,
      dif: d,
      dea: deaVal,
      histogram: hist,
    };
  }

  return result;
}
