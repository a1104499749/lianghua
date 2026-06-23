/**
 * DMI — Directional Movement Index (动向指标).
 *
 * Developed by J. Welles Wilder. Measures trend direction and strength.
 *
 * +DM = high - prevHigh  (if positive and > -(low - prevLow), else 0)
 * -DM = prevLow - low    (if positive and > (high - prevHigh), else 0)
 * TR = true range
 * +DI = 100 * EMA(+DM, n) / EMA(TR, n)  (Wilder's smoothing)
 * -DI = 100 * EMA(-DM, n) / EMA(TR, n)
 * DX = 100 * |+DI - -DI| / (+DI + -DI)
 * ADX = EMA(DX, m)  (Wilder's smoothing)
 * ADXR = (ADX + ADX[m periods ago]) / 2
 *
 * Default params: [14, 14] — n=14, m=14.
 */

import { trueRange, wilderSmooth } from './utils';
import type { KLineBar } from './types';

/**
 * Calculate DMI (Directional Movement Index).
 *
 * @param bars   - Input K-line data
 * @param params - [n, m] e.g. [14, 14]
 * @returns Array of objects with `time`, `pdi`, `mdi`, `adx`, `adxr`
 */
export function calcDMI(
  bars: KLineBar[],
  params: number[],
): Array<Record<string, number | string>> {
  const n = params[0] ?? 14;
  const m = params[1] ?? 14;

  const len = bars.length;
  const result: Array<Record<string, number | string>> = new Array(len);

  if (len < n + m) {
    for (let i = 0; i < len; i++) {
      result[i] = { time: bars[i].time, pdi: NaN, mdi: NaN, adx: NaN, adxr: NaN };
    }
    return result;
  }

  const highs = bars.map((b) => b.high);
  const lows = bars.map((b) => b.low);
  const closes = bars.map((b) => b.close);

  const tr = trueRange(highs, lows, closes);

  // Compute +DM and -DM
  const plusDM: number[] = new Array(len).fill(0);
  const minusDM: number[] = new Array(len).fill(0);

  for (let i = 1; i < len; i++) {
    const upMove = highs[i] - highs[i - 1];
    const downMove = lows[i - 1] - lows[i];

    if (upMove > downMove && upMove > 0) {
      plusDM[i] = upMove;
      minusDM[i] = 0;
    } else if (downMove > upMove && downMove > 0) {
      plusDM[i] = 0;
      minusDM[i] = downMove;
    } else {
      plusDM[i] = 0;
      minusDM[i] = 0;
    }
  }

  // Wilder's smoothing
  const smoothedTR = wilderSmooth(tr, n);
  const smoothedPlusDM = wilderSmooth(plusDM, n);
  const smoothedMinusDM = wilderSmooth(minusDM, n);

  // Compute +DI and -DI
  const pdi: number[] = new Array(len).fill(NaN);
  const mdi: number[] = new Array(len).fill(NaN);
  const dx: number[] = new Array(len).fill(NaN);

  for (let i = n - 1; i < len; i++) {
    const atr = smoothedTR[i];
    if (atr === 0) {
      pdi[i] = 0;
      mdi[i] = 0;
    } else {
      pdi[i] = (smoothedPlusDM[i] / atr) * 100;
      mdi[i] = (smoothedMinusDM[i] / atr) * 100;
    }

    const diSum = pdi[i] + mdi[i];
    dx[i] = diSum === 0 ? 0 : (Math.abs(pdi[i] - mdi[i]) / diSum) * 100;
  }

  // ADX = Wilder's smooth of DX
  const adx = wilderSmooth(dx.slice(n - 1), m);
  // Place back into full-length array
  const adxFull: number[] = new Array(len).fill(NaN);
  for (let i = 0; i < adx.length; i++) {
    adxFull[n - 1 + i] = adx[i];
  }

  // ADXR = (current ADX + ADX from m periods ago) / 2
  const adxr: number[] = new Array(len).fill(NaN);
  const adxStart = n - 1 + m - 1; // index where ADX first has valid value after smoothing
  for (let i = adxStart + m - 1; i < len; i++) {
    adxr[i] = (adxFull[i] + adxFull[i - m]) / 2;
  }

  // Build result
  for (let i = 0; i < len; i++) {
    result[i] = {
      time: bars[i].time,
      pdi: Number.isNaN(pdi[i]) ? NaN : Math.round(pdi[i] * 10000) / 10000,
      mdi: Number.isNaN(mdi[i]) ? NaN : Math.round(mdi[i] * 10000) / 10000,
      adx: Number.isNaN(adxFull[i]) ? NaN : Math.round(adxFull[i] * 10000) / 10000,
      adxr: Number.isNaN(adxr[i]) ? NaN : Math.round(adxr[i] * 10000) / 10000,
    };
  }

  return result;
}
