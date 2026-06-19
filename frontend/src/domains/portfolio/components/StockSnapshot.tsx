/**
 * StockSnapshot — 股票行情快照卡片
 *
 * 显示：代码、名称、最新价、涨跌额、涨跌幅、开盘/最高/最低/昨收
 * 数据来自 market-data snapshot（futu-api 实时行情）
 */

import { getSnapshotApiV1MarketDataSnapshotGet } from '@infrastructure/api/generated/lianghuaQuantAPI';
import { cn } from '@shared/utils/cn';
import { useQuery } from '@tanstack/react-query';
import { Activity, TrendingDown, TrendingUp } from 'lucide-react';

export interface StockSnapshotProps {
  code: string;
  className?: string;
}

interface SnapshotRow {
  code: string;
  name?: string;
  last_price?: number;
  prev_close?: number;
  open_price?: number;
  high_price?: number;
  low_price?: number;
}

function parseSnapshot(resp: unknown): SnapshotRow | null {
  const rows = (resp as { rows?: unknown[] } | undefined)?.rows;
  const data = Array.isArray(rows) ? rows[0] : undefined;
  if (!data || typeof data !== 'object') return null;
  const row = data as Record<string, unknown>;
  return {
    code: String(row.code ?? ''),
    name: row.name ? String(row.name) : undefined,
    last_price: Number(row.last_price ?? 0),
    prev_close: Number(row.prev_close ?? 0),
    open_price: Number(row.open_price ?? row.open ?? 0),
    high_price: Number(row.high_price ?? row.high ?? 0),
    low_price: Number(row.low_price ?? row.low ?? 0),
  };
}

export function StockSnapshot({ code, className }: StockSnapshotProps) {
  const { data, isLoading, error } = useQuery({
    queryKey: ['market-data', 'snapshot', code],
    queryFn: async () => {
      const resp = await getSnapshotApiV1MarketDataSnapshotGet({ codes: code });
      return parseSnapshot(resp as { rows?: unknown[] });
    },
    enabled: !!code,
    staleTime: 10_000,
    retry: 1,
  });

  const s = data;
  const last = s?.last_price ?? 0;
  const prev = s?.prev_close ?? last;
  const change = last - prev;
  const changePct = prev > 0 ? (change / prev) * 100 : 0;
  const isUp = change >= 0;

  if (isLoading) {
    return (
      <div
        className={cn(
          'flex h-24 items-center justify-center rounded-lg border border-border bg-deep-space/40 text-xs text-text-secondary',
          className,
        )}
      >
        加载快照...
      </div>
    );
  }

  if (error || !s || last <= 0) {
    return (
      <div
        className={cn(
          'flex h-24 flex-col items-center justify-center rounded-lg border border-border bg-deep-space/40 px-3 text-center text-xs text-text-secondary',
          className,
        )}
      >
        <span className="font-mono text-text-primary">{code}</span>
        <span className="mt-1">{error ? '快照加载失败' : '暂无行情数据'}</span>
      </div>
    );
  }

  return (
    <div
      className={cn(
        'rounded-lg border border-border bg-deep-space/40 p-3 transition-all hover:border-quantum-green/30 hover:bg-deep-space/60',
        className,
      )}
    >
      <div className="mb-2 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Activity className="h-3.5 w-3.5 text-quantum-green" />
          <div className="flex flex-col">
            <span className="font-display text-sm font-semibold text-text-primary">
              {s.name || code}
            </span>
            {s.name && <span className="font-mono text-[10px] text-text-secondary">{code}</span>}
          </div>
        </div>
        <div className="flex flex-col items-end">
          <span className={cn('font-mono text-lg font-bold tabular-nums', isUp ? 'color-up' : 'color-down')}>
            {last.toFixed(2)}
          </span>
          <span className={cn('flex items-center gap-0.5 font-mono text-xs tabular-nums', isUp ? 'color-up' : 'color-down')}>
            {isUp ? <TrendingUp className="h-3 w-3" /> : <TrendingDown className="h-3 w-3" />}
            {isUp ? '+' : ''}
            {change.toFixed(2)} ({isUp ? '+' : ''}
            {changePct.toFixed(2)}%)
          </span>
        </div>
      </div>

      <div className="grid grid-cols-4 gap-2 border-t border-border/40 pt-2 font-mono text-[10px]">
        <div className="flex flex-col">
          <span className="text-text-secondary">开盘</span>
          <span className="tabular-nums text-text-primary">{(s.open_price ?? 0).toFixed(2)}</span>
        </div>
        <div className="flex flex-col">
          <span className="text-text-secondary">最高</span>
          <span className="tabular-nums text-text-primary">{(s.high_price ?? 0).toFixed(2)}</span>
        </div>
        <div className="flex flex-col">
          <span className="text-text-secondary">最低</span>
          <span className="tabular-nums text-text-primary">{(s.low_price ?? 0).toFixed(2)}</span>
        </div>
        <div className="flex flex-col">
          <span className="text-text-secondary">昨收</span>
          <span className="tabular-nums text-text-primary">{(s.prev_close ?? 0).toFixed(2)}</span>
        </div>
      </div>
    </div>
  );
}

export default StockSnapshot;
