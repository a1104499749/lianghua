/**
 * useFinance - Hook for financial data operations.
 *
 * v1.1: Phase 4 — 新增 useFinanceMetrics / useFinanceTrend / usePeerComparison。
 */

import { useApiQuery, useApiMutation } from '@/hooks/useApi';
import { financeService } from '@/services/financeService';
import analysisService from '@/services/analysisService';
import type { FinanceMetricKey } from '@/types/finance';
import { STALE_TIMES } from '@/config/constants';

/** Get income statement */
export function useIncome(code: string) {
  return useApiQuery(
    ['finance', 'income', code],
    () => financeService.getIncome(code),
    { staleTime: STALE_TIMES.finance, enabled: !!code }
  );
}

/** Get balance sheet */
export function useBalance(code: string) {
  return useApiQuery(
    ['finance', 'balance', code],
    () => financeService.getBalance(code),
    { staleTime: STALE_TIMES.finance, enabled: !!code }
  );
}

/** Get cash flow statement */
export function useCashflow(code: string) {
  return useApiQuery(
    ['finance', 'cashflow', code],
    () => financeService.getCashflow(code),
    { staleTime: STALE_TIMES.finance, enabled: !!code }
  );
}

/** Get company profile */
export function useProfile(code: string) {
  return useApiQuery(
    ['finance', 'profile', code],
    () => financeService.getProfile(code),
    { staleTime: STALE_TIMES.finance, enabled: !!code }
  );
}

/** Get finance overview */
export function useFinanceOverview(code: string) {
  return useApiQuery(
    ['finance', 'overview', code],
    () => financeService.getOverview(code),
    { staleTime: STALE_TIMES.finance, enabled: !!code }
  );
}

/** Sync finance data mutation */
export function useSyncFinance() {
  return useApiMutation(
    (code: string) => financeService.syncFinance(code),
    { invalidateKeys: [['finance']] }
  );
}

// ── Phase 4 ─────────────────────────────────────────────────────

/** Phase 4: 核心指标卡片 */
export function useFinanceMetrics(code: string) {
  return useApiQuery(
    ['finance', 'metrics', code],
    () => analysisService.getFinanceMetrics(code),
    { staleTime: STALE_TIMES.finance, enabled: !!code }
  );
}

/** Phase 4: 趋势图 */
export function useFinanceTrend(code: string, metric: FinanceMetricKey) {
  return useApiQuery(
    ['finance', 'trend', code, metric],
    () => analysisService.getFinanceTrend(code, metric),
    { staleTime: STALE_TIMES.finance, enabled: !!code }
  );
}

/** Phase 4: 同业对标 */
export function usePeerComparison(code: string, peers?: string[]) {
  return useApiQuery(
    ['finance', 'peer', code, (peers ?? []).join(',')],
    () => analysisService.getPeerComparison(code, peers),
    { staleTime: STALE_TIMES.finance, enabled: !!code }
  );
}
