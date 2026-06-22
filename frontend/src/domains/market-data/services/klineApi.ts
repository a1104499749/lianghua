/**
 * KLine API client.
 *
 * Bridges to backend v2 `domains/market_data` (HTTP: GET /api/v1/market-data/kline).
 *
 * 后端 v2.7 真实响应结构（presentation/api/v1/market_data.py）：
 *   {
 *     "code": 0, "data": {
 *       "code": "SH.600000",
 *       "kline_type": "K_DAY",
 *       "rows": [ {time_key, open, high, low, close, volume, ...}, ... ],
 *       "count": 240
 *     }, "message": "ok"
 *   }
 *
 * Wraps `apiClient` (shared/services) so:
 *   - request interceptor injects base URL
 *   - response interceptor unwraps {code, data, message} envelope
 *   - on error throws typed ApiError
 */
import { apiClient } from '@shared/services/apiClient';
import type { KLineDataPoint } from '../types';
import type { KLinePeriod } from '../types/KLinePeriod';

export interface GetKLineParams {
  /** 股票代码，e.g. "SH.600000" / "HK.00700" / "US.AAPL" */
  code: string;
  /** K线周期，e.g. "K_DAY" / "K_5M" / "K_WEEK" */
  kline_type: KLinePeriod;
  /** 开始日期 YYYY-MM-DD */
  start?: string;
  /** 结束日期 YYYY-MM-DD */
  end?: string;
  /** 复权类型 */
  adjust?: 'NONE' | 'QFQ' | 'HFQ';
  /** 返回条数（0 = 全部） */
  count?: number;
}

export interface GetKLineResponse {
  code: string;
  kline_type: KLinePeriod;
  rows: KLineDataPoint[];
  count: number;
}

export interface KLineSummary {
  code: string;
  kline_type: KLinePeriod;
  count?: number;
  start?: string;
  end?: string;
  min_price?: number;
  max_price?: number;
  last_close?: number;
  total_return?: number;
  error?: string;
}

export interface TieredPrefetchTask {
  task_id: string;
  code: string;
  target_kline_type: KLinePeriod;
  adjust: string;
  status: 'pending' | 'running' | 'done' | 'failed';
  progress: number;
  message: string;
  daily?: { kline_type: KLinePeriod; rows: KLineDataPoint[]; count: number };
}

export interface TieredFetchProgress {
  task_id: string;
  code: string;
  target_kline_type: KLinePeriod;
  status: 'pending' | 'running' | 'done' | 'failed';
  progress: number;
  message: string;
  daily_rows: number;
  minute_total_rows: number;
  segments_done: number;
  segments_total: number;
  error?: string;
}

export const klineApi = {
  /**
   * GET /api/v1/market-data/kline
   *
   * 后端 `applications/market_data/services.py::get_kline_summary` 系列
   * 决定是否从缓存 (DuckDB) 或实时拉取。
   */
  async getKLine(params: GetKLineParams): Promise<GetKLineResponse> {
    const { code, kline_type, start, end, adjust = 'NONE', count = 0 } = params;
    const query: Record<string, string | number> = { code, kline_type, adjust, count };
    if (start) query.start = start;
    if (end) query.end = end;
    return apiClient.get<GetKLineResponse>(`/api/v1/market-data/kline`, { params: query });
  },

  /**
   * GET /api/v1/market-data/summary
   *
   * K 线摘要：起止日期、价格区间、收益率。
   */
  async getKLineSummary(code: string, kline_type: KLinePeriod = 'K_DAY'): Promise<KLineSummary> {
    return apiClient.get<KLineSummary>(`/api/v1/market-data/summary`, {
      params: { code, kline_type },
    });
  },

  /**
   * GET /api/v1/market-data/kline/with_factors
   *
   * K线 + 同步计算因子 + IC（实验性）。
   */
  async getKLineWithFactors(params: GetKLineParams & { factors?: string[] }): Promise<{
    code: string;
    kline_type: KLinePeriod;
    kline_rows: KLineDataPoint[];
    factors: Record<string, number>[];
    ic: Record<string, number>;
  }> {
    const { code, kline_type, start, end, adjust = 'NONE', factors } = params;
    return apiClient.get(`/api/v1/market-data/kline/with_factors`, {
      params: {
        code,
        kline_type,
        factors: factors?.join(',') ?? '',
        start: start ?? '',
        end: end ?? '',
        adjust,
      },
    });
  },

  /**
   * POST /api/v1/market-data/kline/fetch-tiered
   *
   * 分层异步预取：立即返回日线，后台分段拉取分钟数据。
   */
  async fetchTiered(code: string, targetKlineType: KLinePeriod = 'K_1M', adjust = 'QFQ'): Promise<TieredPrefetchTask> {
    return apiClient.post<TieredPrefetchTask>('/api/v1/market-data/kline/fetch-tiered', {
      code,
      target_kline_type: targetKlineType,
      adjust,
    });
  },

  /**
   * GET /api/v1/market-data/kline/fetch-progress/{task_id}
   *
   * 查询分层预取任务进度。
   */
  async getFetchProgress(taskId: string): Promise<TieredFetchProgress> {
    return apiClient.get<TieredFetchProgress>(`/api/v1/market-data/kline/fetch-progress/${encodeURIComponent(taskId)}`);
  },

  /**
   * GET /api/v1/market-data/kline/fetch-tasks/{code}
   *
   * 按股票代码列出分层预取任务，用于页面刷新或切换股票后恢复进度。
   */
  async listFetchTasks(
    code: string,
    status?: 'pending' | 'running' | 'done' | 'failed',
  ): Promise<{ tasks: TieredFetchProgress[]; count: number }> {
    const params: Record<string, string> = {};
    if (status) params.status = status;
    return apiClient.get<{ tasks: TieredFetchProgress[]; count: number }>(
      `/api/v1/market-data/kline/fetch-tasks/${encodeURIComponent(code)}`,
      { params },
    );
  },

  /**
   * POST /api/v1/market-data/realtime/subscribe
   *
   * 告诉后端订阅某只股票的实时行情(v2.1 方式 C)
   */
  async realtimeSubscribe(code: string, subtypes?: string[]): Promise<{ code: string; subtypes: string[] }> {
    return apiClient.post('/api/v1/market-data/realtime/subscribe', { code, subtypes });
  },

  /**
   * POST /api/v1/market-data/realtime/unsubscribe
   */
  async realtimeUnsubscribe(code: string, subtypes?: string[]): Promise<{ code: string }> {
    return apiClient.post('/api/v1/market-data/realtime/unsubscribe', { code, subtypes });
  },

  /**
   * GET /api/v1/market-data/realtime/subscription
   *
   * 查询实时订阅状态：额度、已订阅列表、本地状态。
   */
  async getRealtimeSubscriptionStatus(): Promise<{
    connected?: boolean;
    total_used?: number;
    remain?: number;
    own_used?: number;
    subscriptions?: Record<string, string[]>;
    subscribed_codes?: string[];
    pending_unsubscribe?: { code: string; subtype: string }[];
    opend_query_error?: string;
  }> {
    return apiClient.get('/api/v1/market-data/realtime/subscription');
  },
};
