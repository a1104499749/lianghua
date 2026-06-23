/**
 * useMarketDataSnapshot — 实时行情快照共享 Hook
 *
 * 自选股 / 持仓股 / 快照卡片 等组件统一使用同一套底层数据，
 * 避免各自维护 query 逻辑导致数据不一致。
 */

import { getSnapshotApiV1MarketDataSnapshotGet } from '@infrastructure/api/generated/lianghuaQuantAPI';
import { useQuery } from '@tanstack/react-query';
import { useMemo } from 'react';

export interface QuoteSnapshot {
  price: number;
  change: number;
  changePct: number;
  name?: string;
  open?: number;
  high?: number;
  low?: number;
  prevClose?: number;
}

export function parseSnapshotRow(row: Record<string, unknown>): QuoteSnapshot {
  const lastPrice = Number(row.last_price ?? row.lastPrice ?? 0);
  const prevClose = Number(
    row.prev_close ?? row.prev_close_price ?? row.prevClosePrice ?? lastPrice,
  );

  // 优先使用后端已计算好的涨跌额/涨跌幅（兼容多种原始字段名）
  let change = Number(row.change_value ?? row.change_val ?? row.changeVal ?? 0);
  let changePct = Number(row.change_rate ?? row.changeRate ?? 0);

  // 后端未提供时，基于 last/prev 自行计算
  if (change === 0 && lastPrice > 0 && prevClose > 0 && prevClose !== lastPrice) {
    change = lastPrice - prevClose;
  }
  if (changePct === 0 && prevClose > 0 && change !== 0) {
    changePct = (change / prevClose) * 100;
  }
  // 修正 price_spread 被误当作涨跌幅的脏数据（price_spread 是盘口最小变动单位，不应直接显示）
  if (Math.abs(changePct) > 0 && Math.abs(changePct) < 0.05 && Math.abs(change) > 0) {
    changePct = (change / prevClose) * 100;
  }

  return {
    price: lastPrice,
    change,
    changePct,
    name: row.name ? String(row.name) : undefined,
    open: Number(row.open ?? row.open_price ?? row.openPrice ?? 0),
    high: Number(row.high ?? row.high_price ?? row.highPrice ?? 0),
    low: Number(row.low ?? row.low_price ?? row.lowPrice ?? 0),
    prevClose,
  };
}

export function useMarketDataSnapshot(codes: string[]) {
  const { data, isLoading, error } = useQuery<Record<string, QuoteSnapshot>>({
    queryKey: ['market-data', 'snapshot', codes],
    queryFn: async () => {
      if (codes.length === 0) return {};
      const resp = await getSnapshotApiV1MarketDataSnapshotGet({
        codes: codes.join(','),
      });
      const rows = (resp as { rows?: Record<string, unknown>[] })?.rows ?? [];
      const map: Record<string, QuoteSnapshot> = {};
      for (const row of rows) {
        const code = String(row.code ?? '');
        if (code) map[code] = parseSnapshotRow(row);
      }
      return map;
    },
    enabled: codes.length > 0,
    staleTime: 60_000,
    gcTime: 120_000,
    retry: 1,
    refetchOnWindowFocus: false,
    refetchOnReconnect: true,
  });

  const snapshotMap = data ?? {};

  const getQuote = useMemo(
    () =>
      (code: string): QuoteSnapshot =>
        snapshotMap[code] ?? { price: 0, change: 0, changePct: 0 },
    [snapshotMap],
  );

  return {
    snapshotMap,
    getQuote,
    isLoading,
    error,
  };
}
