/**
 * TRIX — Triple Exponentially Smoothed Average (三重指数平滑平均线).
 *
 * TRIX is the percentage rate of change of a triple smoothed EMA.
 *
 * EMA1 = EMA(close, n)
 * EMA2 = EMA(EMA1, n)
 * EMA3 = EMA(EMA2, n)
 * TRIX = (EMA3 - prev_EMA3) / prev_EMA3 * 100
 * TRMA = SMA(TRIX, m)
 *
 * Default params: [14, 20] — n=14, m=20.
 */

import { ema, sma } from './utils';
import type { KLineBar } from './types';

/**
 * Calculate TRIX indicator.
 *
 * @param bars   - Input K-line data
 * @param params - [n, m] e.g. [14, 20]
 * @returns Array of objects with `time`, `trix`, `trma`
 */
export function calcTRIX(
  bars: KLineBar[],
  params: number[],
): Array<Record<string, number | string>> {
  const n = params[0] ?? 14;
  const m = params[1] ?? 20;

  const len = bars.length;
  const result: Array<Record<string, number | string>> = new Array(len);

  if (len < n * 3) {
    for (let i = 0; i < len; i++) {
      result[i] = { time: bars[i].time, trix: NaN, trma: NaN };
    }
    return result;
  }

  const closes = bars.map((b) => b.close);

  // Triple EMA
  const ema1 = ema(closes, n);
  // For EMA2, we need to skip the NaN values at the start
  const ema1ValidStart = n - 1;
  const ema1Valid = ema1.slice(ema1ValidStart);
  const ema2Valid = ema(ema1Valid, n);
  const ema2: number[] = new Array(len).fill(NaN);
  for (let i = 0; i < ema2Valid.length; i++) {
    ema2[ema1ValidStart + i] = ema2Valid[i];
  }

  // EMA3
  const ema2ValidStart = ema1ValidStart + n - 1;
  const ema2ValidArr = ema2.slice(ema2ValidStart).filter((v) => !Number.isNaN(v));
  const ema3Valid = ema(ema2ValidArr, n);
  const ema3: number[] = new Array(len).fill(NaN);
  const ema3ValidStart = ema2ValidStart + n - 1;
  for (let i = 0; i < ema3Valid.length; i++) {
    ema3[ema3ValidStart + i] = ema3Valid[i];
  }

  // Compute TRIX = (EMA3 - prev_EMA3) / prev_EMA3 * 100
  const trix: number[] = new Array(len).fill(NaN);
  for (let i = ema3ValidStart + 1; i < len; i++) {
    const prev = ema3[i - 1];
    const curr = ema3[i];
    if (Number.isNaN(prev) || Number.isNaN(curr) || prev === 0) {
      trix[i] = NaN;
    } else {
      trix[i] = Math.round(((curr - prev) / prev) * 100 * 10000) / 10000;
    }
  }

  // TRMA = SMA(TRIX, m)
  // Find first valid TRIX
  let trixFirstValid = -1;
  for (let i = 0; i < len; i++) {
    if (!Number.isNaN(trix[i])) {
      trixFirstValid = i;
      break;
    }
  }

  const trma: number[] = new Array(len).fill(NaN);
  if (trixFirstValid >= 0) {
    const trixValid = trix.slice(trixFirstValid);
    const trmaValid = sma(trixValid, m);
    for (let i = 0; i < trmaValid.length; i++) {
      trma[trixFirstValid + i] = trmaValid[i];
    }
  }

  // Build result
  for (let i = 0; i < len; i++) {
    result[i] = {
      time: bars[i].time,
      trix: trix[i],
      trma: trma[i],
    };
  }

  return result;
}
