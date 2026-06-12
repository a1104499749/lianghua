/**
 * Statistics API service.
 *
 * The backend `/api/stats/<code>` returns a flat structure
 * `{ price_stats, volume_stats, combined_stats }` which is transformed
 * here to the nested `StatsResponse` shape the UI expects.
 */

import apiClient from './apiClient';
import type {
  StatsParams,
  StatsResponse,
  Annotation,
  CreateAnnotationRequest,
} from '../types/stats';

/**
 * Transform backend response → frontend StatsResponse.
 * Backend wraps payload in `{ code: 0, data: { price_stats, volume_stats, ... } }`.
 */
function transformStatsResponse(raw: any): StatsResponse {
  const d = raw?.data ?? raw ?? {};

  const ps = d.price_stats ?? {};
  const vs = d.volume_stats ?? {};

  return {
    code: d.code ?? '',
    name: d.name ?? d.code ?? '',
    price: {
      current_price: ps.current ?? 0,
      high_price: ps.max ?? 0,
      low_price: ps.min ?? 0,
      avg_price: ps.avg ?? 0,
      price_range: ps.range ?? 0,
      price_range_pct: ps.range_pct ?? 0,
    },
    volume: {
      avg_volume: vs.avg ?? 0,
      max_volume: vs.max ?? 0,
      min_volume: vs.min ?? 0,
      volume_ratio: vs.volume_ratio ?? 0,
      total_volume: vs.total ?? 0,
    },
    // Backend doesn't provide these — use safe defaults
    capital_flow: {
      main_net_inflow: 0,
      retail_net_inflow: 0,
      total_inflow: 0,
      total_outflow: 0,
      inflow_ratio: 0,
    },
    anomalies: {
      total_anomalies: 0,
      divergence_count: 0,
      extreme_volume_count: 0,
      price_spike_count: 0,
    },
    bull_signals: [],
    bear_signals: [],
    // New fields from enhanced backend API
    combined_stats: d.combined_stats ?? undefined,
    turnover_stats: d.turnover_stats ?? undefined,
    limit_up_stats: d.limit_up_stats ?? undefined,
    risk_metrics: d.risk_metrics ?? undefined,
  };
}

export const statsService = {
  /** Get statistics for a stock */
  getStats: async (code: string, params?: StatsParams): Promise<StatsResponse> => {
    const raw = await apiClient.get(`/api/stats/${code}`, { params });
    return transformStatsResponse(raw);
  },

  /** Get intraday statistics */
  getIntradayStats: async (code: string): Promise<StatsResponse> => {
    const raw = await apiClient.get(`/api/stats/${code}/intraday`);
    return transformStatsResponse(raw);
  },

  /** Get annotations for a stock */
  getAnnotations: (code: string): Promise<Annotation[]> =>
    apiClient.get(`/api/annotations/${code}`).then((res: unknown) => {
      const data = res as { annotations: Annotation[] };
      return data.annotations || [];
    }),

  /** Create an annotation */
  createAnnotation: (annotation: CreateAnnotationRequest): Promise<Annotation> =>
    apiClient.post(`/api/annotations/${annotation.code}`, annotation),

  /** Delete an annotation */
  deleteAnnotation: (code: string, id: string): Promise<{ message: string }> =>
    apiClient.delete(`/api/annotations/${code}/${id}`),

  /** Get data summary */
  getDataSummary: (): Promise<Record<string, unknown>> =>
    apiClient.get('/api/data_summary'),
};
