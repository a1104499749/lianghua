/**
 * 因子系统 - 评测 Service
 * 对应后端 /api/events/evaluation
 */

import apiClient from './apiClient';
import type {
  ListEvaluationsParams,
  ListEvaluationsResponse,
} from '../types/evaluation';

export const evaluationService = {
  /** 查询某股票某 feature 的所有评测 */
  listEvaluations: (params: ListEvaluationsParams): Promise<ListEvaluationsResponse> => {
    const q: Record<string, string> = {
      code: params.code,
      kline_type: params.kline_type || 'K_DAY',
    };
    if (params.feature_id) q.feature_id = params.feature_id;
    return apiClient.get('/api/events/evaluation', { params: q });
  },
};
