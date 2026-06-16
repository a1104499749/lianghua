/**
 * useFinance - 财务相关 React Query Hooks
 *
 * 数据流（9 个端点，全部由 orval 生成）：
 * - GET  /api/finance/{code}/income           → useIncome
 * - GET  /api/finance/{code}/balance          → useBalance
 * - GET  /api/finance/{code}/cashflow         → useCashflow
 * - GET  /api/finance/{code}/profile          → useProfile
 * - GET  /api/finance/{code}/overview         → useFinanceOverview
 * - POST /api/finance/{code}/sync             → useSyncFinance (mutation)
 * - GET  /api/finance/metrics                 → useFinanceMetrics
 * - GET  /api/finance/trend                   → useFinanceTrend
 * - GET  /api/finance/peer-comparison         → usePeerComparison
 *
 * 业务转换：纯透传，orval response.data 由 apiClient 已解包，
 * 后端财务结构与前端 types/finance.ts 完全一致，无需额外 transform。
 */

import { useQueryClient } from '@tanstack/react-query';
import {
  useGetIncomeApiFinanceCodeIncomeGet,
  useGetBalanceApiFinanceCodeBalanceGet,
  useGetCashflowApiFinanceCodeCashflowGet,
  useGetProfileApiFinanceCodeProfileGet,
  useGetOverviewApiFinanceCodeOverviewGet,
  useSyncFinancialsApiFinanceCodeSyncPost,
  useFinanceMetricsApiFinanceMetricsGet,
  useFinanceTrendApiFinanceTrendGet,
  useFinancePeerComparisonApiFinancePeerComparisonGet,
} from '@/api/generated';
import { unwrap } from '@/lib/transforms/event';
import type {
  IncomeStatement,
  BalanceSheet,
  CashFlowStatement,
  CompanyProfile,
  FinanceOverview,
  FinanceMetricsResponse,
  FinanceTrendResponse,
  FinancePeerResponse,
  FinanceMetricKey,
} from '@/types/finance';
import { STALE_TIMES } from '@/config/constants';

/** Get income statement */
export function useIncome(code: string) {
  const query = useGetIncomeApiFinanceCodeIncomeGet(
    code,
    undefined,
    {
      query: {
        staleTime: STALE_TIMES.finance,
        enabled: !!code,
        select: (resp: unknown) => unwrap<IncomeStatement[]>(resp) ?? [],
      },
    },
  );
  return {
    data: query.data,
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
  };
}

/** Get balance sheet */
export function useBalance(code: string) {
  const query = useGetBalanceApiFinanceCodeBalanceGet(
    code,
    undefined,
    {
      query: {
        staleTime: STALE_TIMES.finance,
        enabled: !!code,
        select: (resp: unknown) => unwrap<BalanceSheet[]>(resp) ?? [],
      },
    },
  );
  return {
    data: query.data,
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
  };
}

/** Get cash flow statement */
export function useCashflow(code: string) {
  const query = useGetCashflowApiFinanceCodeCashflowGet(
    code,
    undefined,
    {
      query: {
        staleTime: STALE_TIMES.finance,
        enabled: !!code,
        select: (resp: unknown) => unwrap<CashFlowStatement[]>(resp) ?? [],
      },
    },
  );
  return {
    data: query.data,
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
  };
}

/** Get company profile */
export function useProfile(code: string) {
  const query = useGetProfileApiFinanceCodeProfileGet(code, {
    query: {
      staleTime: STALE_TIMES.finance,
      enabled: !!code,
      select: (resp: unknown) => unwrap<CompanyProfile>(resp),
    },
  });
  return {
    data: query.data,
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
  };
}

/** Get finance overview */
export function useFinanceOverview(code: string) {
  const query = useGetOverviewApiFinanceCodeOverviewGet(code, {
    query: {
      staleTime: STALE_TIMES.finance,
      enabled: !!code,
      select: (resp: unknown) => unwrap<FinanceOverview>(resp),
    },
  });
  return {
    data: query.data,
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
  };
}

/** Sync finance data mutation */
export function useSyncFinance() {
  const queryClient = useQueryClient();
  const mutation = useSyncFinancialsApiFinanceCodeSyncPost({
    mutation: {
      onSuccess: () => {
        // 用 /api/finance 前缀匹配所有 finance 相关查询（orval 生成的 key 均为 /api/finance/... 开头）
        queryClient.invalidateQueries({ queryKey: ['/api/finance'] });
      },
    },
  });
  return {
    mutate: (code: string) => {
      mutation.mutate({ code } as never);
    },
    isPending: mutation.isPending,
    isSuccess: mutation.isSuccess,
    isError: mutation.isError,
    error: mutation.error,
  };
}

// ── Phase 4: 财务分析 ─────────────────────────────────────

/** 核心指标卡片 */
export function useFinanceMetrics(code: string) {
  const query = useFinanceMetricsApiFinanceMetricsGet(
    { code },
    {
      query: {
        staleTime: STALE_TIMES.finance,
        enabled: !!code,
        select: (resp: unknown) => unwrap<FinanceMetricsResponse>(resp),
      },
    },
  );
  return {
    data: query.data,
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
  };
}

/** 趋势图 */
export function useFinanceTrend(code: string, metric: FinanceMetricKey) {
  const query = useFinanceTrendApiFinanceTrendGet(
    { code, metric },
    {
      query: {
        staleTime: STALE_TIMES.finance,
        enabled: !!code,
        select: (resp: unknown) => unwrap<FinanceTrendResponse>(resp),
      },
    },
  );
  return {
    data: query.data,
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
  };
}

/** 同业对标 */
export function usePeerComparison(code: string, peers?: string[]) {
  const query = useFinancePeerComparisonApiFinancePeerComparisonGet(
    { code, peers: (peers ?? []).join(',') || undefined },
    {
      query: {
        staleTime: STALE_TIMES.finance,
        enabled: !!code,
        select: (resp: unknown) => unwrap<FinancePeerResponse>(resp),
      },
    },
  );
  return {
    data: query.data,
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
  };
}
