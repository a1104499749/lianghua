/**
 * strategyApi — 策略列表/信号生成/单策略回测 API 客户端
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/strategies.py
 *
 * 所有方法走 @shared/services/apiClient（自动解包 {code, data, message}）。
 * 后端路由前缀：/api/v1/strategy
 */

import { apiClient } from '@shared/services/apiClient';
import type {
  GenerateSignalsRequest,
  GenerateSignalsResponse,
  StrategyBacktestRequest,
  StrategyBacktestResponse,
  StrategyListResponse,
} from '../types';

export const strategyApi = {
  /** GET /strategy/list — 列出已注册策略 */
  async listStrategies(): Promise<StrategyListResponse> {
    return apiClient.get<StrategyListResponse>('/api/v1/strategy/list');
  },

  /** POST /strategy/signals — 生成信号（不含风控） */
  async generateSignals(params: GenerateSignalsRequest): Promise<GenerateSignalsResponse> {
    return apiClient.post<GenerateSignalsResponse>('/api/v1/strategy/signals', {
      code: params.code,
      strategy: params.strategy,
      kline_type: params.kline_type ?? 'K_DAY',
      params: params.params ?? {},
    });
  },

  /** POST /strategy/backtest — 单策略回测（不含风控） */
  async backtest(params: StrategyBacktestRequest): Promise<StrategyBacktestResponse> {
    return apiClient.post<StrategyBacktestResponse>('/api/v1/strategy/backtest', {
      code: params.code,
      strategy: params.strategy,
      kline_type: params.kline_type ?? 'K_DAY',
      params: params.params ?? {},
      initial_capital: params.initial_capital ?? 1_000_000,
    });
  },
};
