/**
 * KDJ — Stochastic Oscillator (随机指标).
 *
 * Chinese market variant of the Stochastic Oscillator with three lines: K, D, J.
 *
 * RSV = (close - lowest(low, n)) / (highest(high, n) - lowest(low, n)) * 100
 * K = SMA(RSV, m1)  (EMA-like smoothing: K = (prev_K * (m1-1) + RSV) / m1)
 * D = SMA(K, m2)    (EMA-like smoothing: D = (prev_D * (m2-1) + K) / m2)
 * J = 3 * K - 2 * D
 *
 * Uses the "Chinese-style" KDJ where K and D are computed with SMA-like
 * recursion (initial seed at period n, then running update).
 *
 * Default params: [9, 3, 3] — n=9, m1=3, m2=3.
 */

import { highest, lowest } from './utils';
import type { KLineBar } from './types';

/**
 * Calculate KDJ indicator.
 *
 * @param bars   - Input K-line data
 * @param params - [n, m1, m2] e.g. [9, 3, 3]
 * @returns Array of objects with `time`, `k`, `d`, `j`
 */
export function calcKDJ(
  bars: KLineBar[],
  params: number[],
): Array<Record<string, number | string>> {
  const n = params[0] ?? 9;
  const m1 = params[1] ?? 3;
  const m2 = params[2] ?? 3;

  const len = bars.length;
  const result: Array<Record<string, number | string>> = new Array(len);

  if (len < n) {
    for (let i = 0; i < len; i++) {
      result[i] = { time: bars[i].time, k: NaN, d: NaN, j: NaN };
    }
    return result;
  }

  const highs = bars.map((b) => b.high);
  const lows = bars.map((b) => b.low);
  const closes = bars.map((b) => b.close);

  const hh = highest(highs, n);
  const ll = lowest(lows, n);

  // Compute RSV
  const rsv: number[] = new Array(len).fill(NaN);
  for (let i = n - 1; i < len; i++) {
    const range = hh[i] - ll[i];
    rsv[i] = range === 0 ? 50 : ((closes[i] - ll[i]) / range) * 100;
  }

  // Compute K with EMA-like smoothing (SMA recursion style)
  // K = (prev_K * (m1-1) + RSV) / m1
  // Seed: first K = RSV[n-1]
  const kArr: number[] = new Array(len).fill(NaN);
  // Compute D similarly
  const dArr: number[] = new Array(len).fill(NaN);
  const jArr: number[] = new Array(len).fill(NaN);

  // Use initial SMA of RSV for first K value (Tongdaxin style)
  // First valid K at index n-1 + m1 - 1 = n+m1-2
  // But in practice, Chinese platforms start K from day n with K = RSV[n-1]
  // then smooth. We follow Tongdaxin convention.

  let prevK = 50; // Initial K value (some platforms use 50, some use first RSV)
  let prevD = 50; // Initial D value

  for (let i = 0; i < len; i++) {
    if (i < n - 1) {
      result[i] = { time: bars[i].time, k: NaN, d: NaN, j: NaN };
      continue;
    }

    const rsvVal = rsv[i];
    const k = (prevK * (m1 - 1) + rsvVal) / m1;
    const d = (prevD * (m2 - 1) + k) / m2;
    const j = 3 * k - 2 * d;

    kArr[i] = Math.round(k * 10000) / 10000;
    dArr[i] = Math.round(d * 10000) / 10000;
    jArr[i] = Math.round(j * 10000) / 10000;

    result[i] = {
      time: bars[i].time,
      k: kArr[i],
      d: dArr[i],
      j: jArr[i],
    };

    prevK = k;
    prevD = d;
  }

  return result;
}
