/**
 * RSI — Relative Strength Index (相对强弱指标).
 *
 * Developed by J. Welles Wilder. Uses Wilder's smoothing (EMA with alpha=1/period)
 * for average gains and average losses.
 *
 * RS = AverageGain / AverageLoss
 * RSI = 100 - 100 / (1 + RS)
 *
 * Default params: [14] — period=14.
 */

import type { KLineBar } from './types';

/**
 * Calculate RSI indicator using Wilder's smoothing method.
 *
 * @param bars   - Input K-line data
 * @param params - [period] e.g. [14]
 * @returns Array of objects with `time`, `value`
 */
export function calcRSI(
  bars: KLineBar[],
  params: number[],
): Array<Record<string, number | string>> {
  const period = params[0] ?? 14;

  const len = bars.length;
  const result: Array<Record<string, number | string>> = new Array(len);

  if (len <= period) {
    for (let i = 0; i < len; i++) {
      result[i] = { time: bars[i].time, value: NaN };
    }
    return result;
  }

  // Calculate initial average gain and loss from first `period` changes
  let avgGain = 0;
  let avgLoss = 0;
  for (let i = 1; i <= period; i++) {
    const change = bars[i].close - bars[i - 1].close;
    if (change > 0) {
      avgGain += change;
    } else {
      avgLoss -= change; // loss is positive
    }
  }
  avgGain /= period;
  avgLoss /= period;

  // First RSI value at index `period`
  let rsi: number;
  if (avgLoss === 0) {
    rsi = 100;
  } else {
    const rs = avgGain / avgLoss;
    rsi = 100 - 100 / (1 + rs);
  }
  // Fill NaN for the first `period` bars (need period+1 bars for first RSI)
  for (let i = 0; i < period; i++) {
    result[i] = { time: bars[i].time, value: NaN };
  }
  result[period] = { time: bars[period].time, value: Math.round(rsi * 10000) / 10000 };

  // Wilder's smoothing for subsequent values
  for (let i = period + 1; i < len; i++) {
    const change = bars[i].close - bars[i - 1].close;
    const gain = change > 0 ? change : 0;
    const loss = change < 0 ? -change : 0;

    avgGain = (avgGain * (period - 1) + gain) / period;
    avgLoss = (avgLoss * (period - 1) + loss) / period;

    if (avgLoss === 0) {
      rsi = 100;
    } else {
      const rs = avgGain / avgLoss;
      rsi = 100 - 100 / (1 + rs);
    }

    result[i] = { time: bars[i].time, value: Math.round(rsi * 10000) / 10000 };
  }

  return result;
}
