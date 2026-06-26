/**
 * usePortfolio — 组合（持仓/订单/资金）React Query hooks
 *
 * v3.9: 移除手写 portfolioApi.ts，所有 API 调用走 orval 生成的 raw 函数（P0-10）。
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.5 + ADR-005 单一真相源。
 * 对应后端 backend/presentation/api/v1/portfolio.py
 *
 * 保留的业务逻辑：
 * - staleTime / gcTime / retry 策略
 * - 4 个 GET 列表接口的响应字段解包（通过 useQuery 的 select 选项）
 * - mutation onSuccess 失效 ['portfolio'] 前缀
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  cancelOrderApiV1PortfolioOrdersCancelPost,
  executeOrderApiV1PortfolioOrdersExecutePost,
  getTradeKlineMarkersApiV1PortfolioTradesKlineMarkersCodeGet,
  listOrdersApiV1PortfolioOrdersGet,
  listPositionsApiV1PortfolioPositionsGet,
  listTradesApiV1PortfolioTradesGet,
  portfolioStatusApiV1PortfolioStatusGet,
  submitOrderApiV1PortfolioOrdersSubmitPost,
  syncStatementsApiV1PortfolioStatementsSyncPost,
  tradesSummaryApiV1PortfolioTradesSummaryGet,
} from '@infrastructure/api/generated/lianghuaQuantAPI';
import type {
  ExecuteOrderRequest,
  KLineMarker,
  Order,
  PortfolioStatus,
  Position,
  StatementSyncResult,
  SubmitOrderRequest,
  Trade,
  TradesSummary,
} from '../types';

/** 持仓列表 Query（select 解包 data.positions） */
export function usePositions() {
  return useQuery<{ positions: Position[] }, Error, Position[]>({
    queryKey: ['portfolio', 'positions'],
    queryFn: ({ signal }) =>
      listPositionsApiV1PortfolioPositionsGet(undefined, signal) as Promise<{
        positions: Position[];
      }>,
    select: (data) => data.positions ?? [],
    staleTime: 15_000,
    gcTime: 60_000,
    retry: 1,
  });
}

/** 组合状态 Query */
export function usePortfolioStatus() {
  return useQuery<PortfolioStatus>({
    queryKey: ['portfolio', 'status'],
    queryFn: ({ signal }) =>
      portfolioStatusApiV1PortfolioStatusGet(undefined, signal) as Promise<PortfolioStatus>,
    staleTime: 15_000,
    gcTime: 60_000,
    retry: 1,
  });
}

/** 订单列表 Query（select 解包 data.orders） */
export function useOrders(params?: { code?: string; status?: string; limit?: number }) {
  return useQuery<{ orders: Order[] }, Error, Order[]>({
    queryKey: ['portfolio', 'orders', params],
    queryFn: ({ signal }) =>
      listOrdersApiV1PortfolioOrdersGet(params, undefined, signal) as Promise<{
        orders: Order[];
      }>,
    select: (data) => data.orders ?? [],
    staleTime: 10_000,
    retry: 1,
  });
}

/** 成交记录 Query（select 解包 data.trades） */
export function useTrades(params?: { code?: string; limit?: number }) {
  return useQuery<{ trades: Trade[] }, Error, Trade[]>({
    queryKey: ['portfolio', 'trades', params],
    queryFn: ({ signal }) =>
      listTradesApiV1PortfolioTradesGet(params, undefined, signal) as Promise<{
        trades: Trade[];
      }>,
    select: (data) => data.trades ?? [],
    staleTime: 10_000,
    retry: 1,
  });
}

/** 成交记录统计摘要 Query */
export function useTradesSummary() {
  return useQuery<TradesSummary>({
    queryKey: ['portfolio', 'trades-summary'],
    queryFn: ({ signal }) =>
      tradesSummaryApiV1PortfolioTradesSummaryGet(undefined, signal) as Promise<TradesSummary>,
    staleTime: 15_000,
    gcTime: 60_000,
    retry: 1,
  });
}

/** 成交 K 线 markers Query（select 解包 data.markers，需 code 启用） */
export function useTradeMarkers(code: string | null) {
  return useQuery<{ markers: KLineMarker[] }, Error, KLineMarker[]>({
    queryKey: ['portfolio', 'trade-markers', code],
    queryFn: ({ signal }) => {
      if (!code) throw new Error('useTradeMarkers: code is required');
      return getTradeKlineMarkersApiV1PortfolioTradesKlineMarkersCodeGet(
        code,
        undefined,
        undefined,
        signal,
      ) as Promise<{ markers: KLineMarker[] }>;
    },
    enabled: !!code,
    select: (data) => data.markers ?? [],
    staleTime: 30_000,
    retry: 1,
  });
}

/** 提交订单 Mutation */
export function useSubmitOrder() {
  const qc = useQueryClient();
  return useMutation<unknown, unknown, SubmitOrderRequest>({
    mutationFn: (payload) =>
      submitOrderApiV1PortfolioOrdersSubmitPost({ ...payload }) as Promise<unknown>,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['portfolio'] });
    },
  });
}

/** 撮合执行订单 Mutation */
export function useExecuteOrder() {
  const qc = useQueryClient();
  return useMutation<unknown, unknown, ExecuteOrderRequest>({
    mutationFn: (payload) =>
      executeOrderApiV1PortfolioOrdersExecutePost({ ...payload }) as Promise<unknown>,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['portfolio'] });
    },
  });
}

/** 撤销订单 Mutation */
export function useCancelOrder() {
  const qc = useQueryClient();
  return useMutation<unknown, unknown, string>({
    mutationFn: (order_id) =>
      cancelOrderApiV1PortfolioOrdersCancelPost({ order_id }) as Promise<unknown>,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['portfolio'] });
    },
  });
}

/** 从对账单同步真实成交与持仓 Mutation */
export function useSyncStatements() {
  const qc = useQueryClient();
  return useMutation<StatementSyncResult, unknown, void>({
    mutationFn: () =>
      syncStatementsApiV1PortfolioStatementsSyncPost() as Promise<StatementSyncResult>,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['portfolio'] });
    },
  });
}
