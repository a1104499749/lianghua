/**
 * Time format utilities for lightweight-charts compatibility.
 *
 * Converts backend time_key format to lightweight-charts v5 compatible Time type.
 * - Daily/Weekly/Monthly (length 10, e.g., "2024-02-26"): returns string as-is
 * - Intraday (length > 10, e.g., "2024-02-26T09:30:00"): converts to UTCTimestamp (seconds)
 */

/**
 * Convert backend time_key to lightweight-charts compatible Time format.
 *
 * Strategy:
 * - Daily/Weekly/Monthly (length === 10, e.g., "2024-02-26"): return string directly
 * - Intraday (length > 10, e.g., "2024-02-26T09:30:00"): convert to Unix timestamp (seconds)
 *
 * lightweight-charts v5 has most stable support for UTCTimestamp (number) for intraday data,
 * avoiding timezone and format issues with string parsing.
 *
 * @param timeKey - Backend time key in format "YYYY-MM-DD" or "YYYY-MM-DDTHH:MM:SS"
 * @returns Time-compatible value (string for daily+, number for intraday)
 */
export function toLwcTime(timeKey: string): string | number {
  // Validate input
  if (!timeKey || typeof timeKey !== 'string') {
    console.warn(`[toLwcTime] Invalid timeKey: ${timeKey}`);
    return 0;
  }

  if (timeKey.length === 10) {
    // Daily/Weekly/Monthly: "YYYY-MM-DD"
    return timeKey;
  }

  // Intraday: "YYYY-MM-DDTHH:MM:SS" → Unix timestamp (seconds)
  const date = new Date(timeKey);

  // Validate parsed date
  if (isNaN(date.getTime())) {
    console.warn(`[toLwcTime] Failed to parse timeKey: ${timeKey}`);
    return 0;
  }

  const timestamp = Math.floor(date.getTime() / 1000);
  return timestamp;
}
