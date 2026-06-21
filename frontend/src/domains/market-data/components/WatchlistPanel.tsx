/**
 * WatchlistPanel — 自选股列表 (左栏)
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §4.2
 *
 * 单行展示：
 *   - 名称(粗) / 代码(细)
 *   - 当前价(粗) / 涨跌幅(色块化)
 *   - 激活行: 今日 K_1M 分时 sparkline（按需懒加载，不引入新接口）
 *   - 涨跌额 (change)
 *
 * 点击切换当前股票 → 同步 currentSymbol 到 useGlobalStore + useKLineDataStore
 * 涨跌幅排序、股票搜索并添加到当前组合
 *
 * 数据源：
 *   - useWatchlistStore（自选股列表，持久化到 localStorage）
 *   - useSnapshot（futu-api 实时行情快照，React Query）
 */

import { usePositions } from '@domains/portfolio/hooks/usePortfolio';
import { usePortfolioGroupStore } from '@domains/portfolio/store/usePortfolioGroupStore';
import { Button, Input } from '@shared/components/ui';
import { useKLineDataStore } from '@domains/market-data/store/useKLineDataStore';
import { useGlobalStore } from '@shared/store/useGlobalStore';
import { cn } from '@shared/utils/cn';
import { useQuery } from '@tanstack/react-query';
import {
  Plus,
  Search,
  Star,
  TrendingDown,
  TrendingUp,
  X,
  Loader2,
} from 'lucide-react';
import { useMemo, useRef, useState } from 'react';
import { useWatchlistStore, type WatchlistItem } from '../store/useWatchlistStore';
import { getSnapshotApiV1MarketDataSnapshotGet } from '@infrastructure/api/generated/lianghuaQuantAPI';
import { searchStockApiV1MarketDataSearchGet } from '@infrastructure/api/generated/lianghuaQuantAPI';
import { TimeShareSparkline } from './TimeShareSparkline';

interface QuoteSnapshot {
  price: number;
  change: number;
  changePct: number;
  name?: string;
}

function parseSnapshotRow(row: Record<string, unknown>): QuoteSnapshot {
  const lastPrice = Number(row.last_price ?? row.lastPrice ?? 0);
  const prevClose = Number(
    row.prev_close ?? row.prev_close_price ?? row.prevClosePrice ?? lastPrice,
  );

  // 优先使用后端已计算好的涨跌额/涨跌幅（兼容多种原始字段名）
  let change = Number(row.change_value ?? row.change_val ?? row.changeVal ?? 0);
  let changePct = Number(
    row.change_rate ?? row.price_spread ?? row.priceSpread ?? row.changeRate ?? 0,
  );

  // 后端未提供时，基于 last/prev 自行计算
  if (change === 0 && lastPrice > 0 && prevClose > 0 && prevClose !== lastPrice) {
    change = lastPrice - prevClose;
  }
  if (changePct === 0 && prevClose > 0 && change !== 0) {
    changePct = (change / prevClose) * 100;
  }

  return {
    price: lastPrice,
    change,
    changePct,
    name: row.name ? String(row.name) : undefined,
  };
}

interface SearchResult {
  code: string;
  name: string;
  market?: string;
}

export interface WatchlistPanelProps {
  className?: string;
}

export function WatchlistPanel({ className }: WatchlistPanelProps) {
  // 数据源：当前激活组合的股票 + 持仓股（自动合并去重）
  const activeGroup = usePortfolioGroupStore((s) => s.getActiveGroup());
  const { data: positions } = usePositions();

  const items: WatchlistItem[] = useMemo(() => {
    const groupStocks: WatchlistItem[] = (activeGroup?.stocks ?? []).map((s) => ({
      code: s.code,
      name: s.name,
      market: s.market,
      addedAt: s.addedAt,
    }));
    const holdingStocks: WatchlistItem[] = (positions ?? []).map((p) => ({
      code: p.code,
      name: p.name || p.code,
      market: 'ashare' as const,
      addedAt: 0,
    }));
    // 去重（code 相同时保留持仓版本）
    const map = new Map<string, WatchlistItem>();
    for (const s of groupStocks) map.set(s.code, s);
    for (const s of holdingStocks) map.set(s.code, s);
    return Array.from(map.values());
  }, [activeGroup, positions]);

  const selectedCode = useWatchlistStore((s) => s.selectedCode);
  const selectCode = useWatchlistStore((s) => s.selectCode);

  // K 线加载触发链：点击股票时同步到 useGlobalStore + useKLineDataStore
  const setCurrentGlobalSymbol = useGlobalStore((s) => s.setCurrentSymbol);
  const setCurrentKLineSymbol = useKLineDataStore((s) => s.setCurrentSymbol);

  const [keyword, setKeyword] = useState('');
  const [sortBy, setSortBy] = useState<'default' | 'changePct'>('default');
  const [searchOpen, setSearchOpen] = useState(false);
  const searchRef = useRef<HTMLDivElement>(null);

  // 批量拉取自选股实时快照（futu-api）
  const codes = useMemo(() => items.map((i) => i.code), [items]);
  const { data: snapshotMap } = useQuery<Record<string, QuoteSnapshot>>({
    queryKey: ['watchlist-snapshot', codes],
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

  // 股票搜索（futu-api）
  const { data: searchResults, isLoading: searchLoading } = useQuery({
    queryKey: ['stock-search', keyword.trim()],
    queryFn: async () => {
      const kw = keyword.trim();
      if (kw.length === 0) return [];
      const resp = await searchStockApiV1MarketDataSearchGet({ keyword: kw });
      const rows = (resp as { rows?: Record<string, unknown>[] })?.rows ?? [];
      return rows
        .map((row) => ({
          code: String(row.code ?? ''),
          name: String(row.name ?? ''),
          market: row.market ? String(row.market) : undefined,
        }))
        .filter((r) => r.code) as SearchResult[];
    },
    enabled: keyword.trim().length > 0 && searchOpen,
    staleTime: 60_000,
    gcTime: 5 * 60_000,
    retry: 1,
  });

  const getQuote = (code: string): QuoteSnapshot =>
    snapshotMap?.[code] ?? { price: 0, change: 0, changePct: 0 };

  const getDisplayName = (item: WatchlistItem): string => {
    if (item.name && item.name !== item.code) return item.name;
    return snapshotMap?.[item.code]?.name || item.code;
  };

  const filtered = useMemo(() => {
    const kw = keyword.trim().toLowerCase();
    const list = kw
      ? items.filter(
          (i) =>
            i.code.toLowerCase().includes(kw) ||
            getDisplayName(i).toLowerCase().includes(kw),
        )
      : items;
    if (sortBy === 'changePct') {
      return [...list].sort(
        (a, b) => getQuote(b.code).changePct - getQuote(a.code).changePct,
      );
    }
    return list;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [items, keyword, sortBy, snapshotMap]);

  /** 点击股票：同步三个 store，触发 K 线刷新 + 因子异步计算 */
  const handleSelect = (code: string) => {
    selectCode(code);
    setCurrentGlobalSymbol(code);
    setCurrentKLineSymbol(code);
  };

  /** 从当前激活组合移除 */
  const handleRemove = (code: string) => {
    const groupId = activeGroup?.id;
    if (groupId) {
      usePortfolioGroupStore.getState().removeStock(groupId, code);
    }
  };

  /** 从搜索结果添加股票到当前组合 */
  const handleAddSearchResult = (result: SearchResult) => {
    const groupId = activeGroup?.id;
    if (!groupId) return;
    usePortfolioGroupStore.getState().addStock(groupId, {
      code: result.code,
      name: result.name,
      market: (result.market as 'ashare' | 'hkstock' | 'usstock') || 'ashare',
    });
    setKeyword('');
    setSearchOpen(false);
    handleSelect(result.code);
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
          <Star className="h-3.5 w-3.5 text-quantum-blue-light" />
          <span className="font-display text-sm font-semibold">自选股</span>
          <span className="font-mono text-[10px] text-text-secondary">({items.length})</span>
        </div>
        <div className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="icon"
            className="h-6 w-6"
            onClick={() => setSortBy(sortBy === 'default' ? 'changePct' : 'default')}
            aria-label="排序"
            title={sortBy === 'default' ? '按涨跌幅排序' : '恢复默认排序'}
          >
            {sortBy === 'changePct' ? (
              <TrendingUp className="h-3.5 w-3.5 text-quantum-blue-light" />
            ) : (
              <TrendingDown className="h-3.5 w-3.5 text-text-secondary" />
            )}
          </Button>
        </div>
      </div>

      {/* Search */}
      <div className="shrink-0 border-b border-border px-3 py-2">
        <div className="relative" ref={searchRef}>
          <Search className="pointer-events-none absolute left-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-text-secondary" />
          <Input
            value={keyword}
            onChange={(e) => {
              setKeyword(e.target.value);
              setSearchOpen(true);
            }}
            onFocus={() => setSearchOpen(true)}
            placeholder="搜索代码/名称并添加"
            className="h-7 pl-7 pr-7 font-mono text-xs"
          />
          {keyword && (
            <button
              type="button"
              onClick={() => {
                setKeyword('');
                setSearchOpen(false);
              }}
              className="absolute right-1.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-text-secondary hover:bg-white/10 hover:text-text-primary"
              aria-label="清空"
            >
              <X className="h-3 w-3" />
            </button>
          )}

          {searchOpen && keyword.trim().length > 0 && (
            <div className="absolute z-20 mt-1 max-h-60 w-full overflow-auto rounded-md border border-border bg-deep-space-2/95 py-1 shadow-lg backdrop-blur">
              {searchLoading ? (
                <div className="flex items-center justify-center gap-2 px-3 py-4 text-xs text-text-secondary">
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  搜索中…
                </div>
              ) : !searchResults || searchResults.length === 0 ? (
                <div className="px-3 py-4 text-center text-xs text-text-secondary">
                  未找到匹配股票
                </div>
              ) : (
                <ul>
                  {searchResults.map((result) => (
                    <li key={result.code}>
                      <button
                        type="button"
                        onClick={() => handleAddSearchResult(result)}
                        className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left hover:bg-white/5"
                      >
                        <div className="flex min-w-0 flex-1 flex-col">
                          <span className="truncate text-xs font-medium text-text-primary">
                            {result.name}
                          </span>
                          <span className="font-mono text-[10px] text-text-secondary">
                            {result.code}
                          </span>
                        </div>
                        <Plus className="h-3.5 w-3.5 shrink-0 text-quantum-blue-light" />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      </div>

      {/* List */}
      <div className="flex-1 overflow-y-auto scrollbar-thin">
        {filtered.length === 0 ? (
          <div className="px-3 py-8 text-center text-xs text-text-secondary">
            {keyword.trim() ? '未找到匹配项' : '暂无自选股，上方搜索添加'}
          </div>
        ) : (
          <ul className="divide-y divide-border/40">
            {filtered.map((item) => (
              <WatchlistRow
                key={item.code}
                item={item}
                displayName={getDisplayName(item)}
                quote={getQuote(item.code)}
                active={selectedCode === item.code}
                onClick={() => handleSelect(item.code)}
                onRemove={(e) => {
                  e.stopPropagation();
                  handleRemove(item.code);
                }}
              />
            ))}
          </ul>
        )}
      </div>
    </aside>
  );
}

interface WatchlistRowProps {
  item: WatchlistItem;
  displayName: string;
  quote: QuoteSnapshot;
  active: boolean;
  onClick: () => void;
  onRemove: (e: React.MouseEvent) => void;
}

function WatchlistRow({ item, displayName, quote, active, onClick, onRemove }: WatchlistRowProps) {
  const isUp = quote.changePct >= 0;
  const hasData = quote.price > 0;

  return (
    <li className="list-none">
      <button
        type="button"
        onClick={onClick}
        className={cn(
          'group flex w-full cursor-pointer items-center justify-between gap-2 px-3 py-2 text-left transition-colors',
          'focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-quantum-blue',
          active ? 'bg-quantum-blue/15 glow-blue' : 'hover:bg-white/5',
        )}
      >
        {/* 左侧：名称 + 代码 */}
        <div className="flex min-w-0 flex-1 flex-col">
          <span className="truncate text-xs font-semibold text-text-primary">{displayName}</span>
          <span className="font-mono text-[10px] text-text-secondary">{item.code}</span>
        </div>

        {/* 中部：激活行展示今日分时 sparkline */}
        {active && hasData && (
          <div className="shrink-0">
            <TimeShareSparkline code={item.code} isUp={isUp} />
          </div>
        )}

        {/* 右侧：当前价 + 涨跌幅 */}
        <div className="flex shrink-0 flex-col items-end gap-0.5">
          {hasData ? (
            <>
              <span
                className={cn(
                  'font-mono text-[13px] font-semibold leading-none tabular-nums',
                  isUp ? 'color-up' : 'color-down',
                )}
              >
                {quote.price.toFixed(2)}
              </span>
              <span
                className={cn(
                  'flex items-center gap-1 font-mono text-[10px] tabular-nums leading-none',
                  isUp ? 'color-up' : 'color-down',
                )}
              >
                {isUp ? '+' : ''}
                {quote.change.toFixed(2)}
                <span className="opacity-70">·</span>
                {isUp ? '+' : ''}
                {quote.changePct.toFixed(2)}%
              </span>
            </>
          ) : (
            <span className="font-mono text-[10px] text-text-tertiary">--</span>
          )}
        </div>

        <span
          role="button"
          tabIndex={-1}
          onClick={onRemove}
          className="invisible h-5 w-5 shrink-0 rounded-sm text-text-secondary hover:bg-destructive/20 hover:text-destructive group-hover:visible"
          aria-label={`删除 ${displayName}`}
          title="删除自选"
        >
          <X className="h-3 w-3" />
        </span>
      </button>
    </li>
  );
}

export default WatchlistPanel;
