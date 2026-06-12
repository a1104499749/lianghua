/**
 * useStats - Hook for statistics operations.
 * P0-P3完整统计Hook
 * 纯净版 - 无兼容性代码
 */
import { useApiQuery, useApiMutation } from '@/hooks/useApi';
import { statsService } from '@/services/statsService';
import type { StatsParams } from '@/types/stats';
import { STALE_TIMES } from '@/config/constants';

/**
 * P0+P1: 获取股票基础统计
 */
export function useStockStats(code: string, params?: StatsParams) {
  return useApiQuery(
    ['stats', code, params],
    () => statsService.getStats(code, params),
    {
      staleTime: STALE_TIMES.stats,
      enabled: !!code,
    }
  );
}

/**
 * P2: 获取支撑压力位统计
 */
export function useSupportResistanceStats(code: string, params?: StatsParams & { lookback?: number }) {
  return useApiQuery(
    ['stats', 'support_resistance', code, params],
    () => statsService.getSupportResistance(code, params),
    {
      staleTime: STALE_TIMES.stats,
      enabled: !!code,
    }
  );
}

/**
 * P2: 获取放量回测统计
 */
export function useVolumeSpikeBacktest(code: string, params?: StatsParams) {
  return useApiQuery(
    ['stats', 'volume_spike_backtest', code, params],
    () => statsService.getVolumeSpikeBacktest(code, params),
    {
      staleTime: STALE_TIMES.stats,
      enabled: !!code,
    }
  );
}

/**
 * P3: 获取分钟线分层统计
 */
export function useIntradayLayeredStats(code: string, params?: StatsParams) {
  return useApiQuery(
    ['stats', 'intraday_layered', code, params],
    () => statsService.getIntradayLayeredStats(code, params),
    {
      staleTime: STALE_TIMES.stats,
      enabled: !!code,
    }
  );
}

/**
 * 获取分时统计
 */
export function useIntradayStats(code: string) {
  return useApiQuery(
    ['stats', 'intraday', code],
    () => statsService.getIntradayStats(code),
    {
      staleTime: STALE_TIMES.stats,
      enabled: !!code,
    }
  );
}

/**
 * 获取数据概览
 */
export function useDataSummary() {
  return useApiQuery(
    ['stats', 'summary'],
    () => statsService.getDataSummary(),
    { staleTime: STALE_TIMES.stats }
  );
}

/**
 * 清理统计结果 Mutation
 */
export function useClearStats() {
  return useApiMutation(
    (code: string) => statsService.clearStats(code),
    {
      invalidateKeys: [['stats'], ['stats', 'summary']],
    }
  );
}

/**
 * 重新计算统计结果 Mutation
 */
export function useRecalculateStats() {
  return useApiMutation(
    ({ code, params }: { code: string; params?: { kline_type?: string; start?: string; end?: string } }) =>
      statsService.recalculateStats(code, params),
    {
      invalidateKeys: [['stats'], ['stats', 'summary']],
    }
  );
}
