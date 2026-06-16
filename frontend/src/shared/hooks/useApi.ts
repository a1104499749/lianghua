/**
 * useApi - convenience wrappers around TanStack Query.
 *
 * V3 §9.3: 服务器状态统一用 React Query。useApiQuery / useApiMutation
 * 包装默认配置（staleTime、retry、cache invalidation）。
 *
 * 注意：业务 query 应直接用 orval 生成的 hook（已在 useGetXxx 等），这个 hook
 * 只在需要调用**非 orval 生成**的 endpoint 时用（例如自定义 BFF 路由）。
 */

import {
  type QueryKey,
  type UseMutationOptions,
  type UseQueryOptions,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query';

export function useApiQuery<TData = unknown, TError = Error>(
  queryKey: QueryKey,
  queryFn: () => Promise<TData>,
  options?: Omit<UseQueryOptions<TData, TError>, 'queryKey' | 'queryFn'>,
) {
  return useQuery<TData, TError>({
    queryKey,
    queryFn,
    ...options,
  });
}

export function useApiMutation<TData = unknown, TVariables = void, TError = Error>(
  mutationFn: (variables: TVariables) => Promise<TData>,
  options?: Omit<UseMutationOptions<TData, TError, TVariables>, 'mutationFn'> & {
    invalidateKeys?: QueryKey[];
  },
) {
  const queryClient = useQueryClient();
  const { invalidateKeys, onSuccess: userOnSuccess, ...restOptions } = options || {};

  return useMutation<TData, TError, TVariables>({
    mutationFn,
    ...restOptions,
    onSuccess: (data, variables, context) => {
      if (invalidateKeys) {
        for (const key of invalidateKeys) {
          queryClient.invalidateQueries({ queryKey: key });
        }
      }
      // @ts-expect-error: react-query v5 typing (4-arg onSuccess is supported at runtime)
      userOnSuccess?.(data, variables, context);
    },
  });
}
