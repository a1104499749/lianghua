/**
 * KLine API client.
 *
 * Bridges to backend v2 `domains/market_data` (HTTP: GET /api/v1/market_data/kline/{code}).
 *
 * Wraps `apiClient` (shared/infrastructure) so:
 *   - request interceptor injects base URL
 *   - response interceptor unwraps {code, data, message} envelope
 *   - on error throws typed ApiError
 */
import { apiClient } from '@shared/services/apiClient';
import type { KLineDataPoint } from '../types';
import type { KLinePeriod } from '../types/KLinePeriod';

export interface GetKLineParams {
  code: string;
  period: KLinePeriod;
  start?: string;  // YYYY-MM-DD
  end?: string;
  adjust?: 'NONE' | 'FORWARD' | 'BACKWARD';
  limit?: number;
}

export interface GetKLineResponse {
  code: string;
  period: KLinePeriod;
  data: KLineDataPoint[];
  cached: boolean;
}

export const klineApi = {
  /**
   * GET /api/v1/market_data/kline/{code}
   *
   * Returns K-line points for the given stock code and period.
   * Backend `domains/market_data/applications/services.py::get_kline` decides
   * whether to read from cache (DuckDB) or fetch fresh from futu.
   */
  async getKLine(params: GetKLineParams): Promise<GetKLineResponse> {
    const { code, period, start, end, adjust = 'FORWARD', limit } = params;
    const query: Record<string, string | number> = { period, adjust };
    if (start) query.start = start;
    if (end) query.end = end;
    if (limit) query.limit = limit;
    return apiClient.get<GetKLineResponse>(`/api/v1/market_data/kline/${encodeURIComponent(code)}`, {
      params: query,
    });
  },

  /**
   * GET /api/v1/market_data/kline/{code}/with_ma — convenience for backtest preview.
   */
  async getKLineWithMA(params: GetKLineParams & { maPeriods: number[] }): Promise<GetKLineResponse> {
    const { code, period, maPeriods, start, end, adjust = 'FORWARD' } = params;
    return apiClient.get(`/api/v1/market_data/kline/${encodeURIComponent(code)}/with_ma`, {
      params: { period, ma_periods: maPeriods.join(','), start, end, adjust },
    });
  },
};
