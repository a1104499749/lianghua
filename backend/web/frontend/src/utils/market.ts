/**
 * Market utility functions.
 * Derives market type from stock code, provides color/label mappings.
 */

import type { MarketType } from '@/types/common';
import { COLORS } from '@/config/constants';

/**
 * Derive the market type from a stock code string.
 * Supports "SH.600519", "SZ.000001", "HK.00700", "US.AAPL" format.
 * Falls back to 'SH' for unknown prefixes.
 */
export function getMarketFromCode(code: string): MarketType {
  const prefix = code.split('.')[0]?.toUpperCase();
  if (prefix === 'SH') return 'SH';
  if (prefix === 'SZ') return 'SZ';
  if (prefix === 'HK') return 'HK';
  if (prefix === 'US') return 'US';
  // Fallback heuristics
  if (code.startsWith('6')) return 'SH';
  if (code.startsWith('0') || code.startsWith('3')) return 'SZ';
  return 'SH';
}

/**
 * Get the accent color for a given market type.
 */
export function getMarketColor(market: MarketType): string {
  const colorMap: Record<MarketType, string> = {
    SH: COLORS.marketSH,
    SZ: COLORS.marketSZ,
    HK: COLORS.marketHK,
    US: COLORS.marketUS,
  };
  return colorMap[market];
}

/**
 * Get a short Chinese label for a market type.
 */
export function getMarketLabel(market: MarketType): string {
  const labelMap: Record<MarketType, string> = {
    SH: '沪',
    SZ: '深',
    HK: '港',
    US: '美',
  };
  return labelMap[market];
}

/**
 * Parse a stock code into market and symbol parts.
 * "SH.600519" → { market: 'SH', symbol: '600519' }
 */
export function parseStockCode(code: string): {
  market: MarketType;
  symbol: string;
} {
  const parts = code.split('.');
  if (parts.length === 2) {
    return { market: parts[0] as MarketType, symbol: parts[1] };
  }
  return { market: getMarketFromCode(code), symbol: code };
}

/**
 * Build a display string for a stock (e.g. "沪 600519").
 */
export function formatStockCode(code: string): string {
  const { market, symbol } = parseStockCode(code);
  return `${getMarketLabel(market)} ${symbol}`;
}

/**
 * Determine if a price change is positive (up), negative (down), or flat.
 */
export function getPriceDirection(change: number): 'up' | 'down' | 'flat' {
  if (change > 0) return 'up';
  if (change < 0) return 'down';
  return 'flat';
}

/**
 * Get the color for a price change (red=up, green=down in China convention).
 */
export function getPriceColor(change: number): string {
  if (change > 0) return COLORS.colorUp;
  if (change < 0) return COLORS.colorDown;
  return COLORS.textSecondary;
}
