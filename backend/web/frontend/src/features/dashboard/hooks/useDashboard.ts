/**
 * useDashboard - Hook for dashboard data aggregation.
 */

import { useApiQuery } from '@/hooks/useApi';
import { backtestService } from '@/services/backtestService';
import { alertService } from '@/services/alertService';
import { statsService } from '@/services/statsService';
import { STALE_TIMES } from '@/config/constants';

/** Get backtest summaries for dashboard */
export function useDashboardBacktests() {
  return useApiQuery(
    ['dashboard', 'backtests'],
    () => backtestService.getBacktestResults(),
    { staleTime: STALE_TIMES.backtest }
  );
}

/** Get recent alerts for dashboard */
export function useDashboardAlerts() {
  return useApiQuery(
    ['dashboard', 'alerts'],
    () => alertService.getHistory(),
    { staleTime: STALE_TIMES.alerts }
  );
}

/** Get data summary for dashboard */
export function useDashboardSummary() {
  return useApiQuery(
    ['dashboard', 'summary'],
    () => statsService.getDataSummary(),
    { staleTime: STALE_TIMES.stats }
  );
}
