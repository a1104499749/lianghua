/**
 * backtestApi — 回测/多策略对比 API 客户端
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/backtests.py
 *
 * 所有方法走 @shared/services/apiClient（自动解包 {code, data, message}）。
 * 后端路由前缀：/api/v1/backtest
 */

import { apiClient } from '@shared/services/apiClient';
import type {
  MultiStrategyRequest,
  MultiStrategyResponse,
  RunBacktestRequest,
  RunBacktestResponse,
} from '../types';

export const backtestApi = {
  /** POST /backtest/run — 执行单次回测 */
  async run(params: RunBacktestRequest): Promise<RunBacktestResponse> {
    return apiClient.post<RunBacktestResponse>('/api/v1/backtest/run', {
      code: params.code,
      strategy: params.strategy,
      kline_type: params.kline_type ?? 'K_DAY',
      params: params.params ?? {},
      initial_capital: params.initial_capital ?? 1_000_000,
      execution: params.execution ?? null,
    });
  },

  /** POST /backtest/multi — 多策略对比 */
  async multi(params: MultiStrategyRequest): Promise<MultiStrategyResponse> {
    return apiClient.post<MultiStrategyResponse>('/api/v1/backtest/multi', {
      code: params.code,
      kline_type: params.kline_type ?? 'K_DAY',
      strategies: params.strategies,
      initial_capital: params.initial_capital ?? 1_000_000,
      execution: params.execution ?? null,
    });
  },
};
