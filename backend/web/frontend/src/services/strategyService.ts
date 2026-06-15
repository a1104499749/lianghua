/**
 * Strategy analysis API service.
 *
 * v1.1: 接入 /api/strategies/list 真实接口; 同时保留本地 BUILTIN_STRATEGIES 兜底。
 */

import apiClient from './apiClient';
import type {
  StrategyInfo,
  StrategyAnalysisResult,
} from '@/types/strategy';
import type { StrategyCard } from '@/types/strategy-plugin';

/** 静态策略目录（与后端 strategies/registry.py 同步） */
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
   * Phase 4: 从后端拉取策略清单（含分类 / 状态 / 参数规格）
   * 失败时降级到本地静态目录
   */
  fetchStrategyCards: async (): Promise<StrategyCard[]> => {
    try {
      const raw = await apiClient.get<{ strategies: StrategyCard[] }>('/api/strategies/list');
      return raw.strategies ?? [];
    } catch (e) {
      console.warn('[strategyService] fetchStrategyCards failed, fallback to client-side registry', e);
      const { BUILT_IN_STRATEGIES } = await import('@/types/strategy-plugin');
      return BUILT_IN_STRATEGIES;
    }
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
