/**
 * useBacktest - Hook for backtest operations.
 */

import { useApiQuery, useApiMutation } from '@/hooks/useApi';
import { backtestService } from '@/services/backtestService';
import type { BacktestParams, BacktestResult, BacktestSummary } from '@/types/backtest';
import { STALE_TIMES } from '@/config/constants';

/** Get backtest results list */
export function useBacktestResults() {
  return useApiQuery<BacktestSummary[]>(
    ['backtest', 'results'],
    () => backtestService.getBacktestResults(),
    { staleTime: STALE_TIMES.backtest }
  );
}

/** Run backtest mutation */
export function useRunBacktest() {
  return useApiMutation(
    ({ code, params }: { code: string; params: BacktestParams }) =>
      backtestService.runBacktest(code, params),
    {
      invalidateKeys: [['backtest', 'results']],
    }
  );
}

/** Run all backtests mutation */
export function useRunAllBacktest() {
  return useApiMutation(
    () => backtestService.runAllBacktest(),
    {
      invalidateKeys: [['backtest', 'results']],
    }
  );
}
