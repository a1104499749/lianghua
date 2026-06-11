/**
 * Strategy analysis API service.
 *
 * The backend does not expose a `/api/strategies` endpoint — the supported
 * strategies (ma_cross, multi_ma) are hardcoded in the backend and matched
 * here as a static list.
 */

import apiClient from './apiClient';
import type {
  StrategyInfo,
  StrategyAnalysisResult,
} from '@/types/strategy';

/** Hardcoded strategy list matching the backend's supported strategies. */
const BUILTIN_STRATEGIES: StrategyInfo[] = [
  {
    id: 'ma_cross',
    name: '均线交叉',
    description: '短期均线上穿/下穿长期均线产生买卖信号',
    category: 'trend',
    params: { short_period: 5, long_period: 20 },
  },
  {
    id: 'multi_ma',
    name: '多均线系统',
    description: '多条均线排列组合判断趋势方向',
    category: 'trend',
    params: { periods: [5, 10, 20, 60] },
  },
];

export const strategyService = {
  /** Return the list of built-in strategies (no API call needed). */
  fetchStrategies: async (): Promise<StrategyInfo[]> => {
    return BUILTIN_STRATEGIES;
  },

  /**
   * Run strategy analysis for a given stock.
   * @param code Stock code
   * @param strategyId Strategy ID to analyze with
   */
  fetchStrategyAnalysis: async (
    code: string,
    strategyId: string,
  ): Promise<StrategyAnalysisResult> => {
    return apiClient.get<StrategyAnalysisResult>(
      `/api/backtest_results`,
      { params: { code, strategy_id: strategyId } },
    );
  },
};

export default strategyService;
