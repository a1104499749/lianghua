/**
 * usePortfolioHooks — OrderPanel 对接后端 portfolio 服务的 hooks
 *
 * 依据 docs/API架构升级/后端DDD重构迁移计划-v2.md §3
 *   - React Query 包装 portfolioApi
 *   - 不写本地"假订单"——所有订单都走后端
 */
import {
  type UseMutationResult,
  type UseQueryResult,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query';
import {
  type OrderDto,
  type PortfolioStatus,
  portfolioApi,
  type SubmitOrderRequest,
  type SubmitOrderResponse,
} from '../services/portfolioApi';

export function usePortfolioStatus(): UseQueryResult<PortfolioStatus, Error> {
  return useQuery({
    queryKey: ['portfolio', 'status'],
    queryFn: () => portfolioApi.getStatus(),
    staleTime: 30_000,
  });
}

export function useOrders(params?: { code?: string; status?: string; limit?: number }) {
  return useQuery({
    queryKey: ['portfolio', 'orders', params],
    queryFn: () => portfolioApi.listOrders(params),
    staleTime: 10_000,
  });
}

export function useSubmitOrder(): UseMutationResult<SubmitOrderResponse, Error, SubmitOrderRequest> {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (req: SubmitOrderRequest) => portfolioApi.submitOrder(req),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['portfolio', 'orders'] });
      void qc.invalidateQueries({ queryKey: ['portfolio', 'status'] });
    },
  });
}

export function useExecuteOrder() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (params: { orderId: string; currentPrice: number; currentDate: string }) =>
      portfolioApi.executeOrder(params.orderId, params.currentPrice, params.currentDate),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['portfolio'] });
    },
  });
}

export type { OrderDto, PortfolioStatus, SubmitOrderRequest, SubmitOrderResponse };
