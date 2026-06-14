/**
 * Time format utilities for lightweight-charts compatibility.
 *
 * Converts backend time_key format to lightweight-charts v5 compatible Time type.
 * - Daily/Weekly/Monthly (length 10, e.g., "2024-02-26"): returns string as-is
 * - Intraday (length > 10, e.g., "2024-02-26T09:30:00"): converts to UTCTimestamp (seconds)
 * - Number (Unix timestamp seconds): returns as-is
 */

import type { Time, UTCTimestamp } from 'lightweight-charts';

/**
 * Convert backend time_key to lightweight-charts compatible Time format.
 *
 * Strategy:
 * - number (Unix timestamp seconds): return as-is
 * - Daily/Weekly/Monthly string (length === 10, e.g., "2024-02-26"): return string directly
 * - Intraday string (length > 10, e.g., "2024-02-26T09:30:00"): convert to Unix timestamp (seconds)
 *
 * lightweight-charts v5 has most stable support for UTCTimestamp (number) for intraday data,
 * avoiding timezone and format issues with string parsing.
 *
 * @param timeKey - Backend time key in format "YYYY-MM-DD", "YYYY-MM-DDTHH:MM:SS", or Unix timestamp (number, seconds)
 * @returns Time-compatible value (string for daily+, number for intraday/numeric input)
 */
export function toLwcTime(timeKey: string | number | null | undefined): Time {
  // 静音无效输入警告：markers 渲染时 time_key 可能缺失（不阻断整体渲染）
  // v1.1: 直接降级返回，不打 warn（hover K线时高频触发会刷屏日志）
  if (timeKey === null || timeKey === undefined) {
    return 0 as UTCTimestamp;
  }

  // 数字（Unix 时间戳秒）：直接返回
  if (typeof timeKey === 'number') {
    if (!Number.isFinite(timeKey) || timeKey <= 0) {
      return 0 as UTCTimestamp;
    }
    return timeKey as UTCTimestamp;
  }

  // 非字符串：降级返回 0
  if (typeof timeKey !== 'string') {
    return 0 as UTCTimestamp;
  }

  if (timeKey.length === 0) {
    return 0 as UTCTimestamp;
  }

  if (timeKey.length === 10) {
    // Daily/Weekly/Monthly: "YYYY-MM-DD"
    return timeKey as Time;
  }

  // Intraday: "YYYY-MM-DDTHH:MM:SS" → Unix timestamp (seconds)
  const date = new Date(timeKey);

  // Validate parsed date
  if (isNaN(date.getTime())) {
    // 解析失败也降级（避免日志刷屏）
    return 0 as UTCTimestamp;
  }

  return Math.floor(date.getTime() / 1000) as UTCTimestamp;
}
