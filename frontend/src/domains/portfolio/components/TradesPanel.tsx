/**
 * TradesPanel — 成交记录面板
 *
 * 功能：
 *   - 展示最近成交记录（日期、代码、名称、方向、价格、数量、金额、佣金）
 *   - 按代码筛选
 *   - 刷新成交记录
 *   - 触发对账单 JSON 同步
 */

import { Button, Input } from '@shared/components/ui';
import { cn } from '@shared/utils/cn';
import { Loader2, RefreshCcw, RefreshCw, Search } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useSyncStatements, useTrades, useTradesSummary } from '../hooks';

export interface TradesPanelProps {
  className?: string;
}

function formatDate(v?: string): string {
  if (!v) return '-';
  if (v.length === 8) return `${v.slice(0, 4)}-${v.slice(4, 6)}-${v.slice(6, 8)}`;
  if (v.length >= 10) return v.slice(0, 10);
  return v;
}

function formatMoney(v?: number): string {
  if (v == null || !Number.isFinite(v)) return '-';
  return `¥${v.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export function TradesPanel({ className }: TradesPanelProps) {
  const [filter, setFilter] = useState('');
  const { data: trades, isLoading, error, refetch } = useTrades({ limit: 1000 });
  const { data: summary } = useTradesSummary();
  const syncMutation = useSyncStatements();

  const filtered = useMemo(() => {
    const kw = filter.trim().toLowerCase();
    if (!kw || !trades) return trades ?? [];
    return trades.filter(
      (t) =>
        t.code.toLowerCase().includes(kw) ||
        t.name?.toLowerCase().includes(kw) ||
        t.business_type?.toLowerCase().includes(kw),
    );
  }, [trades, filter]);

  return (
    <div
      className={cn(
        'flex h-full w-full flex-col overflow-hidden rounded-lg border border-border bg-deep-space-2/60',
        className,
      )}
    >
      {/* Header */}
      <div className="flex shrink-0 flex-col gap-2 border-b border-border px-3 py-2">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-1.5">
            <span className="font-display text-sm font-semibold">成交记录</span>
            <span className="font-mono text-[10px] text-text-secondary">({filtered.length})</span>
          </div>
          <div className="flex items-center gap-1">
            <Button
              variant="ghost"
              size="icon"
              className="h-6 w-6"
              onClick={() => refetch()}
              disabled={isLoading}
              title="刷新"
            >
              {isLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
            </Button>
            <Button
              variant="ghost"
              size="icon"
              className="h-6 w-6"
              onClick={() => syncMutation.mutate()}
              disabled={syncMutation.isPending}
              title="从对账单同步"
            >
              {syncMutation.isPending ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <RefreshCcw className="h-3.5 w-3.5" />
              )}
            </Button>
          </div>
        </div>

        <div className="relative">
          <Search className="pointer-events-none absolute left-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-text-secondary" />
          <Input
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder="筛选代码 / 名称 / 业务类型"
            className="h-7 pl-7 font-mono text-xs"
          />
        </div>
      </div>

      {/* Stats */}
      {summary && summary.total_count > 0 && (
        <div className="shrink-0 grid grid-cols-3 gap-2 border-b border-border px-3 py-2">
          <div className="flex flex-col rounded bg-deep-space/40 px-2 py-1.5">
            <span className="text-[10px] text-text-secondary">总成交</span>
            <span className="font-mono text-xs font-semibold text-text-primary">{summary.total_count} 笔</span>
          </div>
          <div className="flex flex-col rounded bg-deep-space/40 px-2 py-1.5">
            <span className="text-[10px] text-text-secondary">买入金额</span>
            <span className="font-mono text-xs font-semibold text-quantum-loss">
              {formatMoney(summary.by_stock.reduce((sum, s) => sum + s.buy_amount, 0))}
            </span>
          </div>
          <div className="flex flex-col rounded bg-deep-space/40 px-2 py-1.5">
            <span className="text-[10px] text-text-secondary">卖出金额</span>
            <span className="font-mono text-xs font-semibold text-quantum-growth">
              {formatMoney(summary.by_stock.reduce((sum, s) => sum + s.sell_amount, 0))}
            </span>
          </div>
        </div>
      )}

      {/* List */}
      <div className="flex-1 overflow-y-auto scrollbar-thin">
        {error ? (
          <div className="px-3 py-8 text-center text-xs text-destructive">加载失败：{(error as Error).message}</div>
        ) : isLoading && !trades ? (
          <div className="flex items-center justify-center gap-1.5 px-3 py-8 text-xs text-text-secondary">
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
            加载成交记录...
          </div>
        ) : filtered.length === 0 ? (
          <div className="px-3 py-8 text-center text-xs text-text-secondary">
            {filter ? '未找到匹配记录' : '暂无成交记录，点击同步按钮导入对账单'}
          </div>
        ) : (
          <ul className="divide-y divide-border/40">
            {filtered.map((trade) => {
              const side = trade.side?.toLowerCase() ?? '';
              const isBuy =
                side === 'buy' || (trade.business_type?.includes('买') && !trade.business_type.includes('卖'));
              return (
                <li
                  key={trade.trade_id}
                  className="group flex flex-col gap-1 px-3 py-2 transition-colors hover:bg-white/5"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex min-w-0 flex-1 items-center gap-2">
                      <span className="truncate font-mono text-xs font-medium text-text-primary">
                        {trade.name || trade.code}
                      </span>
                      <span className="font-mono text-[10px] text-text-secondary">{trade.code}</span>
                    </div>
                    <span
                      className={cn(
                        'shrink-0 rounded px-1.5 py-0.5 font-mono text-[10px] font-medium',
                        isBuy ? 'bg-up/10 text-up' : 'bg-down/10 text-down',
                      )}
                    >
                      {trade.business_type || (isBuy ? '买入' : '卖出')}
                    </span>
                  </div>
                  <div className="flex items-center justify-between font-mono text-[10px] text-text-secondary">
                    <span>{formatDate(trade.settle_date || trade.timestamp)}</span>
                    <span className="tabular-nums text-text-primary">
                      {trade.shares} 股 @ {trade.price.toFixed(2)}
                    </span>
                  </div>
                  <div className="flex items-center justify-between font-mono text-[10px]">
                    <span className="text-text-secondary">
                      金额{' '}
                      <span className="tabular-nums text-text-primary">
                        {formatMoney(trade.amount ?? trade.price * trade.shares)}
                      </span>
                    </span>
                    <span className="text-text-secondary">
                      佣金 <span className="tabular-nums text-text-primary">{trade.commission.toFixed(2)}</span>
                    </span>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </div>
  );
}
