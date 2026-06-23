/**
 * SAR — Parabolic SAR (抛物线转向指标).
 *
 * Developed by J. Welles Wilder. SAR stands for "Stop and Reverse".
 * The indicator provides trailing stop levels that follow price trends.
 *
 * Algorithm:
 *   - Start with first trend direction (up if close[1] > close[0], else down)
 *   - SAR(i) = SAR(i-1) + AF * (EP - SAR(i-1))
 *   - AF (Acceleration Factor) starts at `af` and increases by `af` each
 *     time a new extreme point is reached, up to `afMax`.
 *   - If SAR crosses into the price range of the current bar, trend reverses.
 *
 * Default params: [0.02, 0.2] — af=0.02, afMax=0.2.
 */

import type { KLineBar } from './types';

/**
 * Calculate Parabolic SAR.
 *
 * @param bars   - Input K-line data
 * @param params - [af, afMax] e.g. [0.02, 0.2]
 * @returns Array of objects with `time`, `value`
 */
export function calcSAR(
  bars: KLineBar[],
  params: number[],
): Array<Record<string, number | string>> {
  const afInit = params[0] ?? 0.02;
  const afMax = params[1] ?? 0.2;

  const len = bars.length;
  const result: Array<Record<string, number | string>> = new Array(len);

  if (len === 0) return result;
  if (len === 1) {
    result[0] = { time: bars[0].time, value: NaN };
    return result;
  }

  // Determine initial trend: up if close[1] > close[0]
  let isUp = bars[1].close > bars[0].close;
  let sar: number;
  let ep: number; // Extreme Point
  let af: number;

  if (isUp) {
    sar = bars[0].low;
    ep = bars[1].high;
  } else {
    sar = bars[0].high;
    ep = bars[1].low;
  }
  af = afInit;

  // First bar: no SAR (need at least 2 bars to establish trend)
  result[0] = { time: bars[0].time, value: NaN };
  result[1] = { time: bars[1].time, value: Math.round(sar * 10000) / 10000 };

  for (let i = 2; i < len; i++) {
    const bar = bars[i];

    // Calculate new SAR
    sar = sar + af * (ep - sar);

    // Check for trend reversal
    let reversed = false;
    if (isUp) {
      // In uptrend, SAR must stay below current and previous bar lows
      const minLow = Math.min(bar.low, bars[i - 1].low);
      if (sar > minLow) {
        // Reverse to downtrend
        isUp = false;
        sar = ep;
        ep = bar.low;
        af = afInit;
        reversed = true;
      }
    } else {
      // In downtrend, SAR must stay above current and previous bar highs
      const maxHigh = Math.max(bar.high, bars[i - 1].high);
      if (sar < maxHigh) {
        // Reverse to uptrend
        isUp = true;
        sar = ep;
        ep = bar.high;
        af = afInit;
        reversed = true;
      }
    }

    // Update extreme point and acceleration factor if no reversal
    if (!reversed) {
      if (isUp) {
        if (bar.high > ep) {
          ep = bar.high;
          af = Math.min(af + afInit, afMax);
        }
      } else {
        if (bar.low < ep) {
          ep = bar.low;
          af = Math.min(af + afInit, afMax);
        }
      }
    }

    result[i] = { time: bar.time, value: Math.round(sar * 10000) / 10000 };
  }

  return result;
}
