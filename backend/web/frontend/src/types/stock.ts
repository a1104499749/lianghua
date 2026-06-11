/**
 * Stock-related types used across the application.
 * Separated from common.ts for modularity.
 */

import type { MarketType } from './common';

/** Extended stock info with optional price data */
export interface StockInfo {
  code: string;
  name: string;
  market: MarketType;
  industry?: string;
  price?: number;
  change?: number;
  changePercent?: number;
}

/** Stock search request parameters */
export interface StockSearchParams {
  keyword: string;
  market?: MarketType;
}

/** Watchlist item — extends StockInfo with last-updated timestamp */
export interface WatchlistItem extends StockInfo {
  addedAt: string;
}

/** Stock quote snapshot (from WebSocket or polling) */
export interface StockQuote {
  code: string;
  name: string;
  price: number;
  change: number;
  changePercent: number;
  volume: number;
  turnover: number;
  high: number;
  low: number;
  open: number;
  prevClose: number;
  timestamp: string;
}
