/**
 * factorApi — 因子计算/评价/筛选 API 客户端
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/factors.py
 *
 * 所有方法走 @shared/services/apiClient（自动解包 {code, data, message}）。
 * 后端路由前缀：/api/v1/factor
 */

import { apiClient } from '@shared/services/apiClient';
import type {
  BestFactorsRequest,
  BestFactorsResponse,
  FactorEvaluateRequest,
  FactorEvaluationResult,
  FactorFullEvaluationRequest,
  FactorFullEvaluationResponse,
  FactorListResponse,
  FactorNameRequest,
  FactorNameResponse,
} from '../types';

export const factorApi = {
  /** GET /factor/list — 列出全部因子 */
  async listFactors(): Promise<FactorListResponse> {
    return apiClient.get<FactorListResponse>('/api/v1/factor/list');
  },

  /** POST /factor/evaluate — 单因子综合评价（IC/IR/分层/衰减） */
  async evaluate(params: FactorEvaluateRequest): Promise<FactorEvaluationResult> {
    return apiClient.post<FactorEvaluationResult>('/api/v1/factor/evaluate', {
      code: params.code,
      kline_type: params.kline_type ?? 'K_DAY',
      factor: params.factor,
      forward_days: params.forward_days ?? 5,
      include_decay: params.include_decay ?? true,
    });
  },

  /** POST /factor/full_evaluation — 批量因子全量评价 */
  async fullEvaluation(params: FactorFullEvaluationRequest): Promise<FactorFullEvaluationResponse> {
    return apiClient.post<FactorFullEvaluationResponse>('/api/v1/factor/full_evaluation', {
      code: params.code,
      kline_type: params.kline_type ?? 'K_DAY',
      factors: params.factors,
    });
  },

  /** POST /factor/best — 选出 IR 最高的 top_n 因子 */
  async bestFactors(params: BestFactorsRequest): Promise<BestFactorsResponse> {
    return apiClient.post<BestFactorsResponse>('/api/v1/factor/best', {
      code: params.code,
      kline_type: params.kline_type ?? 'K_DAY',
      top_n: params.top_n ?? 5,
    });
  },

  /** POST /factor/name — LLM 因子命名（Phase 7） */
  async nameFactor(params: FactorNameRequest): Promise<FactorNameResponse> {
    return apiClient.post<FactorNameResponse>('/api/v1/factor/name', {
      factor: params.factor,
      code: params.code,
      kline_type: params.kline_type ?? 'K_DAY',
    });
  },
};
