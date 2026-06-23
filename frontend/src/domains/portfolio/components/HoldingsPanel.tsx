/**
 * HoldingsPanel — 持仓列表（左栏 Tab：持仓）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §4.2
 *
 * 数据源：usePositions（React Query → /api/v1/portfolio/positions）
 * 点击持仓行 → 同步 currentSymbol 到 useGlobalStore + useKLineDataStore，触发 K 线刷新
 */

import { useKLineDataStore } from '@domains/market-data/store/useKLineDataStore';
import { useMarketDataSnapshot } from '@domains/market-data/hooks/useMarketDataSnapshot';
import { usePositions } from '@domains/portfolio/hooks/usePortfolio';
import { Button } from '@shared/components/ui';
import { useGlobalStore } from '@shared/store/useGlobalStore';
import { cn } from '@shared/utils/cn';
import { useQueryClient } from '@tanstack/react-query';
import { Briefcase, RefreshCw, TrendingDown, TrendingUp } from 'lucide-react';
import { useMemo } from 'react';

export interface HoldingsPanelProps {
  className?: string;
}

export function HoldingsPanel({ className }: HoldingsPanelProps) {
  const qc = useQueryClient();
  const { data: positions, isLoading, error } = usePositions();
  const currentSymbol = useGlobalStore((s) => s.currentSymbol);
  const setCurrentGlobalSymbol = useGlobalStore((s) => s.setCurrentSymbol);
  const setCurrentKLineSymbol = useKLineDataStore((s) => s.setCurrentSymbol);

  // 持仓股与自选股共用同一套实时快照逻辑
  const codes = useMemo(() => (positions ?? []).map((p) => p.code), [positions]);
  const { snapshotMap } = useMarketDataSnapshot(codes);

  const enrichedPositions = useMemo(() => {
    return (positions ?? []).map((pos) => {
      const quote = snapshotMap[pos.code];
      if (!quote || quote.price <= 0) return pos;
      const currentPrice = quote.price;
      const marketValue = currentPrice * pos.shares;
      const unrealizedPnl = (currentPrice - pos.entry_price) * pos.shares;
      const unrealizedPnlPct =
        pos.entry_price > 0
          ? ((currentPrice - pos.entry_price) / pos.entry_price) * 100
          : 0;
      return {
        ...pos,
        current_price: currentPrice,
        market_value: marketValue,
        unrealized_pnl: unrealizedPnl,
        unrealized_pnl_pct: unrealizedPnlPct,
      };
    });
  }, [positions, snapshotMap]);

  const handleClick = (code: string) => {
    setCurrentGlobalSymbol(code);
    setCurrentKLineSymbol(code);
  };

  const handleRefresh = () => {
    qc.invalidateQueries({ queryKey: ['portfolio', 'positions'] });
    qc.invalidateQueries({ queryKey: ['market-data', 'snapshot', codes] });
  };

  return (
    <aside
      className={cn(
        'flex h-full w-full flex-col overflow-hidden rounded-lg border border-border bg-deep-space-2/60',
        className,
      )}
    >
      {/* Header */}
      <div className="flex shrink-0 items-center justify-between border-b border-border px-3 py-2">
        <div className="flex items-center gap-1.5">
          <Briefcase className="h-3.5 w-3.5 text-quantum-green" />
          <span className="font-display text-sm font-semibold">持仓</span>
          <span className="font-mono text-[10px] text-text-secondary">
            ({enrichedPositions?.length ?? 0})
          </span>
        </div>
        <Button
          variant="ghost"
          size="icon"
          className="h-6 w-6"
          onClick={handleRefresh}
          disabled={isLoading}
          title="刷新持仓"
        >
          {isLoading ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
        </Button>
      </div>

      {/* List */}
      <div className="flex-1 overflow-y-auto scrollbar-thin">
        {isLoading ? (
          <div className="px-3 py-8 text-center text-xs text-text-secondary">加载中...</div>
        ) : error ? (
          <div className="px-3 py-8 text-center text-xs text-destructive">
            加载失败：{(error as Error).message}
          </div>
        ) : !enrichedPositions || enrichedPositions.length === 0 ? (
          <div className="px-3 py-8 text-center text-xs text-text-secondary">暂无持仓</div>
        ) : (
          <ul className="divide-y divide-border/40">
            {enrichedPositions.map((pos) => {
              const isUp = pos.unrealized_pnl >= 0;
              const active = pos.code === currentSymbol;
              return (
                <li
                  key={pos.code}
                  onClick={() => handleClick(pos.code)}
                  className={cn(
                    'group flex cursor-pointer items-center justify-between gap-2 px-3 py-2 transition-colors hover:bg-white/5',
                    active && 'bg-quantum-green/10',
                  )}
                >
                  <div className="flex min-w-0 flex-1 flex-col">
                    <span className="truncate text-xs font-medium text-text-primary">
                      {pos.name || pos.code}
                    </span>
                    <span className="font-mono text-[10px] text-text-secondary">
                      {pos.shares} 股 @ {(pos.entry_price ?? 0).toFixed(2)}
                    </span>
                  </div>
                  <div className="flex flex-col items-end gap-0.5">
                    <span
                      className={cn(
                        'font-mono text-sm tabular-nums',
                        isUp ? 'color-up' : 'color-down',
                      )}
                    >
                      {(pos.current_price ?? 0).toFixed(2)}
                    </span>
                    <span
                      className={cn(
                        'flex items-center gap-0.5 font-mono text-[10px] tabular-nums',
                        isUp ? 'color-up' : 'color-down',
                      )}
                    >
                      {isUp ? (
                        <TrendingUp className="h-2.5 w-2.5" />
                      ) : (
                        <TrendingDown className="h-2.5 w-2.5" />
                      )}
                      {isUp ? '+' : ''}
                      {(pos.unrealized_pnl_pct ?? 0).toFixed(2)}%
                    </span>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </aside>
  );
}

export default HoldingsPanel;
