/**
 * usePortfolio — 组合（持仓/订单/资金）React Query hooks
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.5
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  type KLineMarker,
  type Order,
  type PortfolioStatus,
  type Position,
  portfolioApi,
  type Trade,
  type TradesSummary,
} from '../services/portfolioApi';

/** 持仓列表 Query */
export function usePositions() {
  return useQuery<Position[]>({
    queryKey: ['portfolio', 'positions'],
    queryFn: () => portfolioApi.getPositions(),
    staleTime: 15_000,
    gcTime: 60_000,
    retry: 1,
  });
}

/** 组合状态 Query */
export function usePortfolioStatus() {
  return useQuery<PortfolioStatus>({
    queryKey: ['portfolio', 'status'],
    queryFn: () => portfolioApi.getStatus(),
    staleTime: 15_000,
    gcTime: 60_000,
    retry: 1,
  });
}

/** 订单列表 Query */
export function useOrders(params?: { code?: string; status?: string; limit?: number }) {
  return useQuery<Order[]>({
    queryKey: ['portfolio', 'orders', params],
    queryFn: () => portfolioApi.getOrders(params),
    staleTime: 10_000,
    retry: 1,
  });
}

/** 成交记录 Query */
export function useTrades(params?: { code?: string; limit?: number }) {
  return useQuery<Trade[]>({
    queryKey: ['portfolio', 'trades', params],
    queryFn: () => portfolioApi.getTrades(params),
    staleTime: 10_000,
    retry: 1,
  });
}

/** 成交记录统计摘要 Query */
export function useTradesSummary() {
  return useQuery<TradesSummary>({
    queryKey: ['portfolio', 'trades-summary'],
    queryFn: () => portfolioApi.getTradesSummary(),
    staleTime: 15_000,
    gcTime: 60_000,
    retry: 1,
  });
}

/** 成交 K 线 markers Query */
export function useTradeMarkers(code: string | null) {
  return useQuery<KLineMarker[]>({
    queryKey: ['portfolio', 'trade-markers', code],
    queryFn: () => {
      if (!code) throw new Error('useTradeMarkers: code is required');
      return portfolioApi.getTradeMarkers(code);
    },
    enabled: !!code,
    staleTime: 30_000,
    retry: 1,
  });
}

/** 提交订单 Mutation */
export function useSubmitOrder() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Parameters<typeof portfolioApi.submitOrder>[0]) => portfolioApi.submitOrder(payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['portfolio'] });
    },
  });
}

/** 撮合执行订单 Mutation */
export function useExecuteOrder() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Parameters<typeof portfolioApi.executeOrder>[0]) => portfolioApi.executeOrder(payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['portfolio'] });
    },
  });
}

/** 撤销订单 Mutation */
export function useCancelOrder() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (order_id: string) => portfolioApi.cancelOrder(order_id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['portfolio'] });
    },
  });
}

/** 从对账单同步真实成交与持仓 Mutation */
export function useSyncStatements() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => portfolioApi.syncStatements(),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['portfolio'] });
    },
  });
}
