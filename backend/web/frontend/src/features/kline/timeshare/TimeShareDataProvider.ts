/**
 * TimeShareDataProvider — Fetches and prepares intraday time-share chart data.
 *
 * Uses K_5M (5-minute) K-line data filtered for trading hours.
 * Computes the average price line (VWAP-like: cumulative amount / cumulative volume).
 * Filters out lunch break period (11:30-13:00 for A-share).
 *
 * T01: 基础架构
 * TODO: T02 面板重构后接入渲染层
 */

import { apiKlineApiKlineCodeGet } from '@/api/generated';
import type { KLineDataPoint } from '@/types/kline';

/** A single time-share data point (price + avg line) */
export interface TimeSharePoint {
  /** HH:MM time string */
  time: string;
  /** Current price at this minute */
  price: number;
  /** Average price (cumulative amount / cumulative volume) */
  avgPrice: number;
  /** Volume at this minute */
  volume: number;
}

/** Result of time-share data preparation */
export interface TimeShareResult {
  /** Price data points for the area series */
  priceData: { time: string; value: number }[];
  /** Average price line data */
  avgLineData: { time: string; value: number }[];
  /** Previous close price (for reference line) */
  prevClose: number;
  /** Stock code */
  code: string;
}

/** Lunch break window (A-share) */
const LUNCH_START = '11:30';
const LUNCH_END = '13:00';

/**
 * Check if a time string (HH:MM) falls within the lunch break period.
 */
function isLunchBreak(time: string): boolean {
  return time >= LUNCH_START && time < LUNCH_END;
}

/**
 * Filter out lunch break data points and transform K-line to time-share format.
 */
function processData(data: KLineDataPoint[]): TimeSharePoint[] {
  const points: TimeSharePoint[] = [];
  let cumAmount = 0;
  let cumVolume = 0;

  for (const d of data) {
    // Extract HH:MM from time
    const timeStr = typeof d.time_key === 'string' ? d.time_key : '';
    const hhmm = timeStr.length >= 16 ? timeStr.slice(11, 16) : timeStr.slice(0, 5);

    // Skip lunch break
    if (isLunchBreak(hhmm)) continue;

    cumAmount += d.close * d.volume;
    cumVolume += d.volume;

    points.push({
      time: hhmm || timeStr,
      price: d.close,
      avgPrice: cumVolume > 0 ? cumAmount / cumVolume : d.close,
      volume: d.volume,
    });
  }

  return points;
}

export const TimeShareDataProvider = {
  /**
   * Fetch and prepare time-share data for a stock.
   *
   * @param code Stock code (e.g. "SH.600519")
   * @returns TimeShareResult with price data, avg line, and prev close
   *
   * TODO: 替换为真实 API 后端就绪后移除 mock prevClose
   */
  fetchTimeShare: async (code: string): Promise<TimeShareResult> => {
    try {
      const resp = await apiKlineApiKlineCodeGet(code, { type: 'K_5M' as never });
      const rawData = (resp as unknown as { data?: KLineDataPoint[] })?.data ?? [];

      if (!rawData || rawData.length === 0) {
        throw new Error(`No K_5M data for ${code}`);
      }

      const points = processData(rawData);

      // Previous close = first data point's close (or from API if available)
      const prevClose = points.length > 0 ? points[0].price : 0;

      return {
        code,
        priceData: points.map((p) => ({
          time: p.time,
          value: p.price,
        })),
        avgLineData: points.map((p) => ({
          time: p.time,
          value: p.avgPrice,
        })),
        prevClose,
      };
    } catch (error) {
      throw new Error(
        `分时图数据获取失败 (${code}): ${error instanceof Error ? error.message : '未知错误'}`,
      );
    }
  },
};

export default TimeShareDataProvider;
