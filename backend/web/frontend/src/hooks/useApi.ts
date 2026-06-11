/**
 * useApi hook - convenience wrapper around TanStack Query.
 * Provides a unified interface for API data fetching.
 */

import {
  useQuery,
  useMutation,
  useQueryClient,
  type UseQueryOptions,
  type UseMutationOptions,
  type QueryKey,
} from '@tanstack/react-query';

/**
 * Generic useQuery wrapper with type-safe defaults.
 */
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

/**
 * Generic useMutation wrapper with automatic cache invalidation.
 */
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
    onSuccess: (data: TData, variables: TVariables, context: unknown) => {
      if (invalidateKeys) {
        invalidateKeys.forEach((key) => {
          queryClient.invalidateQueries({ queryKey: key });
        });
      }
      (userOnSuccess as ((d: TData, v: TVariables, c: unknown) => void) | undefined)?.(data, variables, context);
    },
  });
}
