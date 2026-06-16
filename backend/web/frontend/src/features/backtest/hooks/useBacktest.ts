/**
 * useBacktest - 回测 React Query Hooks
 *
 * 数据流（3 个 orval hook + 1 个 client 函数）：
 * - GET  /api/backtest_results       → useBacktestResults
 * - GET  /api/backtest/{code}        → useRunBacktest (useMutation 包装 client)
 * - POST /api/backtest_all           → useRunAllBacktest
 *
 * 业务转换：纯透传（后端响应即前端类型，详见 types/backtest.ts）。
 */

import { useMutation, useQueryClient } from '@tanstack/react-query';
import {
  useGetBacktestResultsApiBacktestResultsGet,
  useBacktestAllStocksApiBacktestAllPost,
  apiBacktestGetApiBacktestCodeGet,
} from '@/api/generated';
import { unwrap } from '@/lib/transforms/event';
import type { BacktestParams, BacktestResult, BacktestSummary } from '@/types/backtest';
import { STALE_TIMES } from '@/config/constants';

/** Get list of backtest results */
export function useBacktestResults() {
  const query = useGetBacktestResultsApiBacktestResultsGet(undefined, {
    query: {
      staleTime: STALE_TIMES.backtest,
      select: (resp: unknown) => unwrap<BacktestSummary[]>(resp) ?? [],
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

/** Run backtest mutation (single stock) — wraps GET /api/backtest/{code} */
export function useRunBacktest() {
  const queryClient = useQueryClient();
  const mutation = useMutation<
    BacktestResult,
    Error,
    { code: string; params?: BacktestParams },
    unknown
  >({
    mutationFn: async ({ code, params }) => {
      const resp = await apiBacktestGetApiBacktestCodeGet(code, params as never);
      return unwrap<BacktestResult>(resp) as BacktestResult;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['/api/backtest_results'] });
    },
  });
  return {
    mutate: (
      vars: { code: string; params?: BacktestParams },
      options?: { onSuccess?: (data: BacktestResult) => void; onError?: (err: Error) => void },
    ) => {
      mutation.mutate(vars, {
        onSuccess: (data) => options?.onSuccess?.(data),
        onError: (err) => options?.onError?.(err as Error),
      });
    },
    isPending: mutation.isPending,
    isSuccess: mutation.isSuccess,
    isError: mutation.isError,
    error: mutation.error,
  };
}

/** Run backtest for all stocks (async) */
export function useRunAllBacktest() {
  const queryClient = useQueryClient();
  const mutation = useBacktestAllStocksApiBacktestAllPost({
    mutation: {
      onSuccess: () => {
        queryClient.invalidateQueries({ queryKey: ['/api/backtest_results'] });
      },
    },
  });
  return {
    mutate: () => {
      mutation.mutate({ data: undefined } as never);
    },
    isPending: mutation.isPending,
    isSuccess: mutation.isSuccess,
    isError: mutation.isError,
    error: mutation.error,
  };
}
