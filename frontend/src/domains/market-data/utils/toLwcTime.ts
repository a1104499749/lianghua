/**
 * toLwcTime - Convert backend polymorphic time_key to lightweight-charts Time.
 *
 * This is the ONLY place that knows about the time_key format polymorphism.
 * All 7 ChartTypeAdapters (candlestick/line/heikin-ashi/hollow/ohlc/area/timeshare)
 * route through this function, so changing the time format is a one-line change.
 *
 * - Daily/Weekly/Monthly (length 10, e.g. "2024-02-26"): returns string as-is
 * - Intraday (length > 10, e.g. "2024-02-26T09:30:00"): converts to UTCTimestamp
 * - Number (Unix timestamp seconds): returns as-is
 *
 * Migrated from V2 backend/frontend/src/utils/timeFormat.ts (zero behavior change).
 */
import type { Time, UTCTimestamp } from 'lightweight-charts';

export function toLwcTime(timeKey: string | number | null | undefined): Time {
  if (timeKey === null || timeKey === undefined) {
    return 0 as UTCTimestamp;
  }
  if (typeof timeKey === 'number') {
    if (!Number.isFinite(timeKey) || timeKey <= 0) {
      return 0 as UTCTimestamp;
    }
    return timeKey as UTCTimestamp;
  }
  if (typeof timeKey !== 'string' || timeKey.length === 0) {
    return 0 as UTCTimestamp;
  }
  if (timeKey.length === 10) {
    return timeKey as Time;
  }
  const date = new Date(timeKey);
  if (Number.isNaN(date.getTime())) {
    return 0 as UTCTimestamp;
  }
  return Math.floor(date.getTime() / 1000) as UTCTimestamp;
}
