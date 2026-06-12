/**
 * Statistics API service.
 * P0-P3完整统计服务
 * 纯净版 - 无兼容性代码，直接使用后端新字段结构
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
   * 后端直接返回纯净的新字段结构，无需转换
   */
  getStats: async (code: string, params?: StatsParams): Promise<StatsResponse> => {
    const raw = await apiClient.get(`/api/stats/${code}`, { params });
    return raw?.data ?? raw;
  },

  /**
   * P2: 获取支撑压力位统计
   */
  getSupportResistance: async (
    code: string,
    params?: StatsParams & { lookback?: number }
  ): Promise<SupportResistanceStats> => {
    const raw = await apiClient.get(`/api/stats/${code}/support_resistance`, { params });
    return raw?.data ?? raw;
  },

  /**
   * P2: 获取放量回测统计
   */
  getVolumeSpikeBacktest: async (
    code: string,
    params?: StatsParams
  ): Promise<VolumeSpikeBacktest> => {
    const raw = await apiClient.get(`/api/stats/${code}/volume_spike_backtest`, { params });
    return raw?.data ?? raw;
  },

  /**
   * P3: 获取分钟线分层统计
   */
  getIntradayLayeredStats: async (
    code: string,
    params?: StatsParams
  ): Promise<IntradayLayeredStats> => {
    const raw = await apiClient.get(`/api/stats/${code}/intraday_layered`, { params });
    return raw?.data ?? raw;
  },

  /**
   * 获取分时统计
   */
  getIntradayStats: async (code: string): Promise<any> => {
    const raw = await apiClient.get(`/api/stats/${code}/intraday`);
    return raw?.data ?? raw;
  },

  /**
   * 获取股票标注
   */
  getAnnotations: (code: string): Promise<Annotation[]> =>
    apiClient.get(`/api/annotations/${code}`).then((res: unknown) => {
      const data = res as { annotations: Annotation[] };
      return data.annotations || [];
    }),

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
  clearStats: async (code: string): Promise<{ code: number; data: { deleted_count: number; message: string } }> => {
    return await apiClient.delete(`/api/stats/${code}/clear`);
  },

  /**
   * 重新计算并保存指定股票的所有统计结果
   */
  recalculateStats: async (code: string, params?: { kline_type?: string; start?: string; end?: string }): Promise<{
    code: number;
    data: { cleared_count: number; results: Record<string, string>; message: string };
  }> => {
    return await apiClient.post(`/api/stats/${code}/recalculate`, params || {});
  },
};
