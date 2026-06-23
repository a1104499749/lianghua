/**
 * Shared utility functions for technical indicator calculation.
 *
 * All functions operate on plain `number[]` arrays and return `number[]` of
 * the same length. Positions where data is insufficient (e.g. first `period-1`
 * values for an SMA) are filled with `NaN`.
 *
 * Precision: results are rounded to 4 decimal places to match TA-Lib output.
 */

/**
 * Round a number to 4 decimal places (TA-Lib compatible precision).
 */
export function round4(value: number): number {
  if (Number.isNaN(value)) return value;
  return Math.round(value * 10000) / 10000;
}

/**
 * Simple Moving Average.
 *
 * Computes the arithmetic mean of the last `period` values.
 * First `period - 1` values in the result are NaN.
 *
 * @param data   - Input price series
 * @param period - Lookback window size (>= 1)
 * @returns SMA array, same length as input
 */
export function sma(data: number[], period: number): number[] {
  const len = data.length;
  const result: number[] = new Array(len).fill(NaN);
  if (period <= 0 || len < period) return result;

  let sum = 0;
  for (let i = 0; i < period; i++) {
    sum += data[i];
  }
  result[period - 1] = round4(sum / period);

  for (let i = period; i < len; i++) {
    sum += data[i] - data[i - period];
    result[i] = round4(sum / period);
  }

  return result;
}

/**
 * Wilder's smoothing (EMA with alpha = 1/period).
 *
 * Developed by J. Welles Wilder. Used in RSI, ATR, DMI, etc.
 * The first valid value is the SMA of the first `period` values.
 * Subsequent values use the recurrence:
 *   val[i] = (val[i-1] * (period - 1) + data[i]) / period
 *
 * First `period - 1` values in the result are NaN.
 *
 * @param data   - Input series
 * @param period - Smoothing period (>= 1)
 * @returns Smoothed array, same length as input
 */
export function wilderSmooth(data: number[], period: number): number[] {
  const len = data.length;
  const result: number[] = new Array(len).fill(NaN);
  if (period <= 0 || len < period) return result;

  // Seed with SMA of first `period` values
  let sum = 0;
  for (let i = 0; i < period; i++) {
    sum += data[i];
  }
  let val = sum / period;
  result[period - 1] = round4(val);

  for (let i = period; i < len; i++) {
    val = (val * (period - 1) + data[i]) / period;
    result[i] = round4(val);
  }

  return result;
}

/**
 * Exponential Moving Average.
 *
 * Uses smoothing factor `k = 2 / (period + 1)`.
 * The first valid EMA value (at index `period - 1`) is seeded with the SMA
 * of the first `period` values — matching TA-Lib's convention.
 *
 * @param data   - Input price series
 * @param period - Lookback window size (>= 1)
 * @returns EMA array, same length as input
 */
export function ema(data: number[], period: number): number[] {
  const len = data.length;
  const result: number[] = new Array(len).fill(NaN);
  if (period <= 0 || len < period) return result;

  const k = 2 / (period + 1);

  // Seed with SMA of first `period` values
  let sum = 0;
  for (let i = 0; i < period; i++) {
    sum += data[i];
  }
  let prev = sum / period;
  result[period - 1] = round4(prev);

  for (let i = period; i < len; i++) {
    prev = data[i] * k + prev * (1 - k);
    result[i] = round4(prev);
  }

  return result;
}

/**
 * Rolling standard deviation (population, sample = period).
 *
 * Uses Welford's online algorithm for numerical stability, adapted for
 * a sliding window. First `period - 1` values are NaN.
 *
 * @param data   - Input price series
 * @param period - Lookback window size (>= 2)
 * @returns Standard deviation array, same length as input
 */
export function stdDev(data: number[], period: number): number[] {
  const len = data.length;
  const result: number[] = new Array(len).fill(NaN);
  if (period <= 1 || len < period) return result;

  // Compute initial window mean and variance
  let mean = 0;
  for (let i = 0; i < period; i++) {
    mean += data[i];
  }
  mean /= period;

  let variance = 0;
  for (let i = 0; i < period; i++) {
    const diff = data[i] - mean;
    variance += diff * diff;
  }
  variance /= period;
  result[period - 1] = round4(Math.sqrt(variance));

  // Rolling update: maintain running mean and M2 (sum of squared deviations)
  let runningMean = mean;
  let m2 = variance * period;

  for (let i = period; i < len; i++) {
    const oldVal = data[i - period];
    const newVal = data[i];

    // Remove old value from running stats
    const prevMean = runningMean;
    runningMean += (newVal - oldVal) / period;
    m2 += (newVal - oldVal) * (newVal - runningMean + oldVal - prevMean);

    const variance_i = m2 / period;
    result[i] = round4(Math.sqrt(Math.max(0, variance_i)));
  }

  return result;
}

/**
 * Rolling highest value over `period` window.
 *
 * @param data   - Input series
 * @param period - Lookback window size (>= 1)
 * @returns Highest-high array, same length as input
 */
export function highest(data: number[], period: number): number[] {
  const len = data.length;
  const result: number[] = new Array(len).fill(NaN);
  if (period <= 0 || len < period) return result;

  let max = -Infinity;
  for (let i = 0; i < period; i++) {
    if (data[i] > max) max = data[i];
  }
  result[period - 1] = round4(max);

  for (let i = period; i < len; i++) {
    if (data[i] > max) {
      max = data[i];
    } else if (data[i - period] === max) {
      // Max left the window — recalculate
      max = -Infinity;
      for (let j = i - period + 1; j <= i; j++) {
        if (data[j] > max) max = data[j];
      }
    }
    result[i] = round4(max);
  }

  return result;
}

/**
 * Rolling lowest value over `period` window.
 *
 * @param data   - Input series
 * @param period - Lookback window size (>= 1)
 * @returns Lowest-low array, same length as input
 */
export function lowest(data: number[], period: number): number[] {
  const len = data.length;
  const result: number[] = new Array(len).fill(NaN);
  if (period <= 0 || len < period) return result;

  let min = Infinity;
  for (let i = 0; i < period; i++) {
    if (data[i] < min) min = data[i];
  }
  result[period - 1] = round4(min);

  for (let i = period; i < len; i++) {
    if (data[i] < min) {
      min = data[i];
    } else if (data[i - period] === min) {
      // Min left the window — recalculate
      min = Infinity;
      for (let j = i - period + 1; j <= i; j++) {
        if (data[j] < min) min = data[j];
      }
    }
    result[i] = round4(min);
  }

  return result;
}

/**
 * True Range for each bar.
 *
 * TR = max(high - low, |high - prevClose|, |low - prevClose|)
 *
 * First value (index 0) is simply `high[0] - low[0]` since there is no
 * previous close — matching TA-Lib convention.
 *
 * @param high  - High price series
 * @param low   - Low price series
 * @param close - Close price series
 * @returns True range array, same length as input
 */
export function trueRange(
  high: number[],
  low: number[],
  close: number[],
): number[] {
  const len = high.length;
  const result: number[] = new Array(len).fill(NaN);
  if (len === 0) return result;

  result[0] = round4(high[0] - low[0]);

  for (let i = 1; i < len; i++) {
    const prevClose = close[i - 1];
    const tr = Math.max(
      high[i] - low[i],
      Math.abs(high[i] - prevClose),
      Math.abs(low[i] - prevClose),
    );
    result[i] = round4(tr);
  }

  return result;
}
