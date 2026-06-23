/**
 * DMA — Different of Moving Average (平均线差).
 *
 * DMA = MA(close, short) - MA(close, long)
 * AMA = MA(DMA, m)
 *
 * Default params: [10, 50, 10] — short=10, long=50, m=10.
 */

import { sma } from './utils';
import type { KLineBar } from './types';

/**
 * Calculate DMA (Different of Moving Average).
 *
 * @param bars   - Input K-line data
 * @param params - [short, long, m] e.g. [10, 50, 10]
 * @returns Array of objects with `time`, `dma`, `ama`
 */
export function calcDMA(
  bars: KLineBar[],
  params: number[],
): Array<Record<string, number | string>> {
  const short = params[0] ?? 10;
  const long = params[1] ?? 50;
  const m = params[2] ?? 10;

  const len = bars.length;
  const result: Array<Record<string, number | string>> = new Array(len);

  const closes = bars.map((b) => b.close);

  const maShort = sma(closes, short);
  const maLong = sma(closes, long);

  // Compute DMA
  const dma: number[] = new Array(len).fill(NaN);
  const maxPeriod = Math.max(short, long);
  for (let i = maxPeriod - 1; i < len; i++) {
    dma[i] = Math.round((maShort[i] - maLong[i]) * 10000) / 10000;
  }

  // Compute AMA = SMA(DMA, m)
  // First valid DMA is at maxPeriod-1, need m values for first AMA
  const ama: number[] = new Array(len).fill(NaN);
  const amaStart = maxPeriod - 1 + m - 1;
  if (len > amaStart) {
    // Extract valid DMA values and compute SMA
    const validDmaStart = maxPeriod - 1;
    const validDma = dma.slice(validDmaStart);
    const amaValid = sma(validDma, m);
    for (let i = 0; i < amaValid.length; i++) {
      ama[validDmaStart + i] = amaValid[i];
    }
  }

  // Build result
  for (let i = 0; i < len; i++) {
    result[i] = {
      time: bars[i].time,
      dma: dma[i],
      ama: ama[i],
    };
  }

  return result;
}
