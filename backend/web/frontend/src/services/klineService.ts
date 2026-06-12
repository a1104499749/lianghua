/**
 * K-line data API service.
 */

import apiClient from './apiClient';
import type { KLineDataPoint, KLineParams, KLineWithMAData } from '../types/kline';
import type { StockInfo } from '../types/stock';
import type { MarketType } from '../types/common';

/** Backend /api/kline response */
interface KLineApiResponse {
  code?: string;
  data: KLineDataPoint[];
  error?: string;
  type?: string;
}

/** Backend /api/stocks response shape */
interface BackendStocksResponse {
  stocks: Record<string, { a_share: string; hk: string | null }>;
}

/** Backend /api/search_stocks response shape */
interface BackendSearchResponse {
  code: number;
  data: Array<{ code: string; name: string }>;
}

/** Market snapshot item returned by /api/market_snapshot */
export interface MarketSnapshotItem {
  code: string;
  name: string;
  price: number;
  open: number;
  high: number;
  low: number;
  prevClose: number;
  change: number;
  changePercent: number;
  volume: number;
  turnover: number;
}

/**
 * Extract market type from stock code prefix.
 * e.g. "SH.600905" → "SH", "SZ.002594" → "SZ", "HK.00700" → "HK"
 */
function extractMarket(code: string): MarketType {
  const prefix = code.split('.')[0]?.toUpperCase();
  if (prefix === 'SH' || prefix === 'SZ' || prefix === 'HK' || prefix === 'US') {
    return prefix;
  }
  return 'SH'; // fallback
}

/**
 * Transform backend stocks response into StockInfo[].
 *
 * Backend format:
 *   {stocks: {name: {a_share: "SH.600905", hk: null}}}
 *
 * Output:
 *   [{code: "SH.600905", name: "三峡能源", market: "SH"}, ...]
 *   If hk is non-null, an additional HK entry is generated.
 */
function transformStocks(data: unknown): StockInfo[] {
  const resp = data as BackendStocksResponse;
  if (!resp || !resp.stocks || typeof resp.stocks !== 'object') {
    console.warn('[klineService] getStocks: unexpected response format, returning []');
    return [];
  }

  const result: StockInfo[] = [];
  for (const [name, info] of Object.entries(resp.stocks)) {
    if (info.a_share) {
      result.push({
        code: info.a_share,
        name,
        market: extractMarket(info.a_share),
      });
    }
    if (info.hk) {
      result.push({
        code: info.hk,
        name,
        market: extractMarket(info.hk),
      });
    }
  }
  return result;
}

/**
 * Transform backend search response into StockInfo[].
 *
 * Backend format:
 *   {code: 0, data: [{code: "SH.600519", name: "贵州茅台"}, ...]}
 */
function transformSearchResults(data: unknown): StockInfo[] {
  const resp = data as BackendSearchResponse;
  if (!resp || resp.code !== 0 || !Array.isArray(resp.data)) {
    console.warn('[klineService] searchStocks: unexpected response format, returning []');
    return [];
  }
  return resp.data.map((item) => ({
    code: item.code,
    name: item.name,
    market: extractMarket(item.code),
  }));
}

export const klineService = {
  /**
   * Fetch stock list from backend.
   * Backend: {stocks: {name: {a_share, hk}}}
   */
  getStocks: (): Promise<StockInfo[]> =>
    apiClient.get('/api/stocks').then(transformStocks),

  /**
   * Get real-time market snapshot for a list of stock codes.
   * Returns latest prices, changes, volumes etc.
   */
  getMarketSnapshot: (codes: string[]): Promise<MarketSnapshotItem[]> =>
    apiClient.post('/api/market_snapshot', { codes })
      .then((res: unknown) => {
        const response = res as { code: number; data?: MarketSnapshotItem[] };
        return response.data || [];
      }),

  /**
   * Fetch K-line data for a stock.
   * Backend returns {code, type, data: [], error?}
   */
  getKLine: (code: string, params?: KLineParams): Promise<KLineDataPoint[]> =>
    apiClient.get(`/api/kline/${code}`, { params })
      .then((res: unknown) => {
        const apiRes = res as KLineApiResponse;
        if (apiRes.error) {
          console.warn(`[KLine] ${code}: ${apiRes.error}`);
          return [];
        }
        return apiRes.data || [];
      }),

  /** Fetch K-line with moving averages */
  getKLineWithMA: (code: string, params?: KLineParams): Promise<KLineWithMAData[]> =>
    apiClient.get(`/api/kline/${code}/with_ma`, { params })
      .then((res: unknown) => {
        const apiRes = res as KLineApiResponse;
        return apiRes.data || [];
      }),

  /**
   * Search stocks via backend.
   * Backend: {code: 0, data: [{code, name}]}
   */
  searchStocks: (query: string): Promise<StockInfo[]> =>
    apiClient.get('/api/search_stocks', { params: { q: query } })
      .then(transformSearchResults),

  /**
   * Fetch stock data from Futu API and save to DB.
   * @param code Stock code (e.g. "SH.601138")
   * @param klineTypes Optional: specific K-line periods to fetch. If omitted, fetches all.
   */
  fetchStock: (code: string, klineTypes?: string[]): Promise<{ success: boolean; error?: string }> =>
    apiClient.post('/api/fetch_stock', {
      code,
      ...(klineTypes ? { kline_types: klineTypes } : {}),
    })
      .then((res: unknown) => {
        const response = res as { code: number; error?: string };
        if (response.code === 0) {
          return { success: true };
        }
        return { success: false, error: response.error || 'Unknown error' };
      }),

  /**
   * Fetch stock data with full options (date range, force, skip-recent).
   */
  fetchStockWithOptions: (params: {
    code: string;
    klineTypes?: string[];
    start?: string;
    end?: string;
    force?: boolean;
    skipRecentHours?: number;
  }): Promise<{ success: boolean; data?: Record<string, { count: number; status: string }>; error?: string }> =>
    apiClient.post('/api/fetch_stock', {
      code: params.code,
      ...(params.klineTypes ? { kline_types: params.klineTypes } : {}),
      ...(params.start ? { start: params.start } : {}),
      ...(params.end ? { end: params.end } : {}),
      ...(params.force ? { force: params.force } : {}),
      ...(params.skipRecentHours ? { skip_recent_hours: params.skipRecentHours } : {}),
    }).then((res: unknown) => {
      const response = res as { code: number; data?: Record<string, { count: number; status: string }>; error?: string };
      if (response.code === 0) {
        return { success: true, data: response.data };
      }
      return { success: false, error: response.error || 'Unknown error' };
    }),

  /**
   * Fetch all stocks data (triggers background task with WS progress).
   */
  fetchAll: (params?: {
    klineTypes?: string[];
    start?: string;
    end?: string;
    force?: boolean;
    skipRecentHours?: number;
  }): Promise<{ message: string; total: number; kline_types: string[] }> =>
    apiClient.post('/api/fetch_all', params || {}),

  /**
   * Cancel running fetch_all task.
   */
  cancelFetchAll: (): Promise<{ message: string }> =>
    apiClient.post('/api/fetch_cancel'),

  /**
   * Get data coverage status.
   */
  getDataCoverage: (code?: string): Promise<{
    data: Array<{ code: string; kline_type: string; last_fetch: string; record_count: number; status: string }>;
    total: number;
  }> =>
    apiClient.get('/api/data_coverage', { params: code ? { code } : {} }),

  /**
   * Get fetch task status.
   */
  getFetchStatus: (): Promise<{
    running: boolean; progress: number; total: number; current: string; errors: string[];
  }> =>
    apiClient.get('/api/fetch_status').then((res: unknown) => {
      const r = res as { code: number; data: unknown };
      return r.data as { running: boolean; progress: number; total: number; current: string; errors: string[] };
    }),
};
