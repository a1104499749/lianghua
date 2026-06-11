/**
 * useFinance - Hook for financial data operations.
 */

import { useApiQuery, useApiMutation } from '@/hooks/useApi';
import { financeService } from '@/services/financeService';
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
