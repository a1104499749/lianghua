/**
 * 因子系统 - 事件 Service
 * 对应后端 /api/events 蓝图
 */

import apiClient from './apiClient';
import type {
  ListEventsParams,
  ListEventsResponse,
  SignalAlertData,
  KlineType,
} from '../types/event';
import type { FactorValuesResponse, FactorId } from '../types/factorValue';

export const eventService = {
  /** 列出某股票的历史事件 */
  listEvents: (params: ListEventsParams): Promise<ListEventsResponse> => {
    const q: Record<string, string | number> = {
      code: params.code,
      kline_type: params.kline_type || 'K_DAY',
    };
    if (params.feature_id) q.feature_id = params.feature_id;
    if (params.sub_type) q.sub_type = params.sub_type;
    if (params.start) q.start = params.start;
    if (params.end) q.end = params.end;
    if (params.limit) q.limit = params.limit;
    return apiClient.get('/api/events', { params: q });
  },

  /** 实时检测最新 N 根 K 线触发的事件 */
  detectLatest: (params: {
    code: string;
    kline_type?: KlineType;
    lookback?: number;
    broadcast?: boolean;
  }): Promise<{
    code: string;
    kline_type: KlineType;
    events: Array<{
      time_key: string;
      feature_id: string;
      sub_type: string;
      direction: number;
      params_hash: string;
      trigger_price: number;
      factor_values: Record<string, number>;
    }>;
    count: number;
    evaluations: Record<string, unknown>;
  }> => {
    const q: Record<string, string | number | boolean> = {
      code: params.code,
      kline_type: params.kline_type || 'K_DAY',
    };
    if (params.lookback) q.lookback = params.lookback;
    if (params.broadcast) q.broadcast = params.broadcast;
    return apiClient.get('/api/events/latest', { params: q });
  },

  /** 列出 10 个事件元信息 */
  listFeatures: (): Promise<{
    events: Array<{
      feature_id: string;
      name_zh: string;
      description: string;
    }>;
  }> => apiClient.get('/api/events/features'),

  /** 拉取某因子的值序列 */
  getFactorValues: (params: {
    code: string;
    kline_type: KlineType;
    factor_id: FactorId;
    params_hash?: string;
    start?: string;
    end?: string;
  }): Promise<FactorValuesResponse> => {
    const q: Record<string, string> = {
      code: params.code,
      kline_type: params.kline_type,
      factor_id: params.factor_id,
      params_hash: params.params_hash || '',
    };
    if (params.start) q.start = params.start;
    if (params.end) q.end = params.end;
    return apiClient.get('/api/factors/values', { params: q });
  },

  /** 列出 29 个因子元信息 */
  listFactors: (): Promise<{
    factors: Array<{
      factor_id: string;
      category: string;
      description: string;
      default_params: Record<string, unknown>;
      depends_on: string[];
    }>;
    count: number;
  }> => apiClient.get('/api/factors/list'),

  /** 触发预计算 */
  precompute: (params: {
    code: string;
    kline_type: KlineType;
    factor_ids?: string[];
    compute_events?: boolean;
  }): Promise<{
    task_id: string;
    code: string;
    kline_type: KlineType;
    factor_count: number;
    compute_events: boolean;
    status: string;
  }> => {
    return apiClient.post('/api/events/precompute', {
      code: params.code,
      kline_type: params.kline_type || 'K_DAY',
      factor_ids: params.factor_ids || [],
      compute_events: params.compute_events !== false,
    });
  },

  /** 查询预计算任务状态 */
  getTaskStatus: (taskId: string): Promise<{
    task_id: string;
    code: string;
    kline_type: KlineType;
    status: string;
    progress: number;
    total: number;
    detail: string;
    error: string;
    started_at: string;
    finished_at: string;
  }> => apiClient.get(`/api/events/task/${taskId}`),

  /** 列出预设因子组合（A 股经典组合） */
  listPresets: (): Promise<{
    presets: Array<{
      id: string;
      name: string;
      category: string;
      description: string;
      items: Array<{
        feature_id: string;
        sub_type: string;
        params: Record<string, unknown>;
        direction: string;
      }>;
    }>;
    count: number;
  }> => apiClient.get('/api/events/presets'),

  /** 一键应用预设因子组合（同时自动预计算） */
  applyPreset: (params: {
    code: string;
    kline_type: KlineType;
    preset_id: string;
  }): Promise<{
    preset_id: string;
    preset_name: string;
    applied_count: number;
    task_id: string;
    message: string;
  }> =>
    apiClient.post('/api/events/apply_preset', {
      code: params.code,
      kline_type: params.kline_type || 'K_DAY',
      preset_id: params.preset_id,
    }),
};

export type { SignalAlertData };
