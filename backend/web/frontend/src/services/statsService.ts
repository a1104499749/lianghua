/**
 * Statistics API service.
 * P0-P3完整统计服务
 *
 * 统一API架构：
 * - 后端返回 {code: 0, data: {...}, error: ...}
 * - apiClient自动解包data字段
 * - Service层直接使用纯净数据对象
 */
import apiClient from './apiClient';
import type {
  StatsParams,
  StatsResponse,
  SupportResistanceStats,
  VolumeSpikeBacktest,
  IntradayLayeredStats,
  Annotation,
  CreateAnnotationRequest,
} from '../types/stats';

export const statsService = {
  /**
   * P0+P1: 获取股票基础统计
   * apiClient自动解包 {code, data, error} 格式，直接返回StatsResponse
   */
  getStats: async (code: string, params?: StatsParams): Promise<StatsResponse> => {
    return apiClient.get<StatsResponse>(`/api/stats/${code}`, { params });
  },

  /**
   * P2: 获取支撑压力位统计
   */
  getSupportResistance: async (
    code: string,
    params?: StatsParams & { lookback?: number }
  ): Promise<SupportResistanceStats> => {
    return apiClient.get<SupportResistanceStats>(`/api/stats/${code}/support_resistance`, { params });
  },

  /**
   * P2: 获取放量回测统计
   */
  getVolumeSpikeBacktest: async (
    code: string,
    params?: StatsParams
  ): Promise<VolumeSpikeBacktest> => {
    return apiClient.get<VolumeSpikeBacktest>(`/api/stats/${code}/volume_spike_backtest`, { params });
  },

  /**
   * P3: 获取分钟线分层统计
   */
  getIntradayLayeredStats: async (
    code: string,
    params?: StatsParams
  ): Promise<IntradayLayeredStats> => {
    return apiClient.get<IntradayLayeredStats>(`/api/stats/${code}/intraday_layered`, { params });
  },

  /**
   * 获取分时统计
   */
  getIntradayStats: async (code: string): Promise<unknown> => {
    return apiClient.get(`/api/stats/${code}/intraday`);
  },

  /**
   * 获取股票标注
   */
  getAnnotations: (code: string): Promise<Annotation[]> =>
    apiClient.get<{ annotations: Annotation[] }>(`/api/annotations/${code}`)
      .then((data) => data.annotations || []),

  /**
   * 创建标注
   */
  createAnnotation: (annotation: CreateAnnotationRequest): Promise<Annotation> =>
    apiClient.post(`/api/annotations/${annotation.code}`, annotation),

  /**
   * 删除标注
   */
  deleteAnnotation: (code: string, id: string): Promise<{ message: string }> =>
    apiClient.delete(`/api/annotations/${code}/${id}`),

  /**
   * 获取数据概览
   */
  getDataSummary: (): Promise<Record<string, unknown>> =>
    apiClient.get('/api/data_summary'),

  /**
   * 清理指定股票的所有统计结果
   */
  clearStats: (code: string): Promise<{ code: number; data: { deleted_count: number; message: string } }> =>
    apiClient.delete(`/api/stats/${code}/clear`),

  /**
   * 重新计算并保存指定股票的所有统计结果
   */
  recalculateStats: (code: string, params?: { kline_type?: string; start?: string; end?: string }): Promise<{
    code: number;
    data: { cleared_count: number; results: Record<string, string>; message: string };
  }> =>
    apiClient.post(`/api/stats/${code}/recalculate`, params || {}),
};
