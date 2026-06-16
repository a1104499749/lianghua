/**
 * useRisk - 风险管理操作的 React Query Hooks
 *
 * 数据流：
 * - GET  /api/risk/config     → useRiskConfig  (orval: useGetConfigApiRiskConfigGet)
 * - GET  /api/risk/presets    → useRiskPresets (orval: useGetPresetsApiRiskPresetsGet)
 * - POST /api/risk/config     → useUpdateRiskConfig
 * - POST /api/risk/reset      → useResetRiskConfig
 * - POST /api/risk/apply_preset → useApplyRiskPreset
 * - GET  /api/risk/dashboard  → useRiskDashboard
 *
 * 业务转换：
 * - 后端扁平字段（百分比为小数）↔ 前端 RiskConfig（百分比为百分数）
 * - 转换函数在 `lib/transforms/risk.ts`
 */

import { useQueryClient } from '@tanstack/react-query';
import {
  useGetConfigApiRiskConfigGet,
  useUpdateConfigApiRiskConfigPost,
  useResetConfigApiRiskResetPost,
  useGetPresetsApiRiskPresetsGet,
  useApplyPresetApiRiskApplyPresetPost,
  useRiskDashboardApiRiskDashboardGet,
} from '@/api/generated';
import { unwrap } from '@/lib/transforms/event';
import { transformRiskConfig, toBackendFormat } from '@/lib/transforms/risk';
import type { RiskConfig, RiskPreset, RiskDashboard } from '@/types/risk';
import { STALE_TIMES } from '@/config/constants';

/** Get current risk configuration */
export function useRiskConfig() {
  const query = useGetConfigApiRiskConfigGet({
    query: {
      staleTime: STALE_TIMES.risk,
      select: (resp) => transformRiskConfig(unwrap<unknown>(resp)),
    },
  });
  return {
    data: query.data as RiskConfig | undefined,
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isSuccess: query.isSuccess,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
  };
}

/** Get available risk presets */
export function useRiskPresets() {
  const query = useGetPresetsApiRiskPresetsGet({
    query: {
      staleTime: STALE_TIMES.risk,
      // 后端返回 Record<RiskPreset, RiskConfig>，orval 推断为 unknown
      select: (resp) => unwrap<Record<RiskPreset, RiskConfig>>(resp) ?? ({} as Record<RiskPreset, RiskConfig>),
    },
  });
  return {
    data: query.data,
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isSuccess: query.isSuccess,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
  };
}

/** Update risk configuration mutation */
export function useUpdateRiskConfig() {
  const queryClient = useQueryClient();
  const mutation = useUpdateConfigApiRiskConfigPost({
    mutation: {
      onSuccess: () => {
        queryClient.invalidateQueries({ queryKey: ['/api/risk/config'] });
      },
    },
  });
  return {
    mutate: (config: Partial<RiskConfig>) => {
      mutation.mutate({ data: toBackendFormat(config) as never });
    },
    mutateAsync: async (config: Partial<RiskConfig>) => {
      const result = await mutation.mutateAsync({ data: toBackendFormat(config) as never });
      queryClient.invalidateQueries({ queryKey: ['getConfigApiRiskConfigGet'] });
      return transformRiskConfig(unwrap<unknown>(result));
    },
    isPending: mutation.isPending,
    isSuccess: mutation.isSuccess,
    isError: mutation.isError,
    error: mutation.error,
    data: mutation.data,
  };
}

/** Reset risk configuration mutation */
export function useResetRiskConfig() {
  const queryClient = useQueryClient();
  const mutation = useResetConfigApiRiskResetPost({
    mutation: {
      onSuccess: () => {
        queryClient.invalidateQueries({ queryKey: ['/api/risk/config'] });
      },
    },
  });
  return {
    mutate: (
      variables?: void,
      options?: {
        onSuccess?: (data: RiskConfig | null) => void;
        onError?: (err: Error) => void;
      },
    ) => {
      mutation.mutate(undefined, {
        onSuccess: (data) => {
          const next = transformRiskConfig(unwrap<unknown>(data));
          options?.onSuccess?.(next);
        },
        onError: (err) => options?.onError?.(err as Error),
      });
    },
    isPending: mutation.isPending,
    isSuccess: mutation.isSuccess,
    isError: mutation.isError,
    error: mutation.error,
  };
}

/** Apply risk preset mutation */
export function useApplyRiskPreset() {
  const queryClient = useQueryClient();
  const mutation = useApplyPresetApiRiskApplyPresetPost({
    mutation: {
      onSuccess: () => {
        queryClient.invalidateQueries({ queryKey: ['/api/risk/config'] });
      },
    },
  });
  return {
    mutate: (preset: RiskPreset) => {
      mutation.mutate({ data: { preset } as never });
    },
    isPending: mutation.isPending,
    isSuccess: mutation.isSuccess,
    isError: mutation.isError,
    error: mutation.error,
  };
}

/** 风险仪表盘 4-Gauge 数据 */
export function useRiskDashboard() {
  const query = useRiskDashboardApiRiskDashboardGet({
    query: {
      staleTime: STALE_TIMES.risk,
      select: (resp: unknown) => unwrap<RiskDashboard>(resp),
    },
  });
  return {
    data: query.data,
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isError: query.isError,
    error: query.error,
    isSuccess: query.isSuccess,
    refetch: query.refetch,
  };
}
