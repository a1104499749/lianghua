/**
 * WatchlistPanel — 自选股列表 (左栏)
 *
 * 依据 docs/ui/06_UI设计方案_Quant_Terminal_Pro.md §5.1
 *   - 自选股列表 + 实时价格（模拟闪烁动画）
 *   - 点击切换当前股票
 *   - 涨跌幅排序
 *
 * 真实数据：当前只展示列表（实时价格等后端 market_data/quote 接入后再补）
 * 数据源：useWatchlistStore（持久化到 localStorage）
 */

import { Button, Input } from '@shared/components/ui';
import { cn } from '@shared/utils/cn';
import { Plus, Search, Star, TrendingDown, TrendingUp, X } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useWatchlistStore, type WatchlistItem } from '../store/useWatchlistStore';

/** 模拟行情快照（待后端 quote 接口接入后改为 React Query） */
interface QuoteSnapshot {
  price: number;
  change: number;
  changePct: number;
}

function mockQuote(code: string): QuoteSnapshot {
  // 简单哈希生成稳定 mock 数据（同一 code 每次渲染价格一致）
  let h = 0;
  for (let i = 0; i < code.length; i++) h = (h * 31 + code.charCodeAt(i)) >>> 0;
  const base = (h % 1000) / 10 + 5;
  const change = ((h % 200) - 100) / 100;
  return { price: base, change, changePct: (change / base) * 100 };
}

export interface WatchlistPanelProps {
  className?: string;
}

export function WatchlistPanel({ className }: WatchlistPanelProps) {
  const items = useWatchlistStore((s) => s.items);
  const selectedCode = useWatchlistStore((s) => s.selectedCode);
  const selectCode = useWatchlistStore((s) => s.selectCode);
  const removeItem = useWatchlistStore((s) => s.removeItem);

  const [keyword, setKeyword] = useState('');
  const [sortBy, setSortBy] = useState<'default' | 'changePct'>('default');

  const filtered = useMemo(() => {
    const kw = keyword.trim().toLowerCase();
    const list = kw
      ? items.filter((i) => i.code.toLowerCase().includes(kw) || i.name.toLowerCase().includes(kw))
      : items;
    if (sortBy === 'changePct') {
      return [...list].sort((a, b) => mockQuote(b.code).changePct - mockQuote(a.code).changePct);
    }
    return list;
  }, [items, keyword, sortBy]);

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
          <Button variant="ghost" size="icon" className="h-6 w-6" aria-label="添加股票" title="添加自选">
            <Plus className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      {/* Search */}
      <div className="shrink-0 border-b border-border px-3 py-2">
        <div className="relative">
          <Search className="pointer-events-none absolute left-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-text-secondary" />
          <Input
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            placeholder="搜索代码/名称"
            className="h-7 pl-7 font-mono text-xs"
          />
        </div>
      </div>

      {/* List */}
      <div className="flex-1 overflow-y-auto scrollbar-thin">
        {filtered.length === 0 ? (
          <div className="px-3 py-8 text-center text-xs text-text-secondary">
            {keyword ? '未找到匹配项' : '暂无自选股，点击 + 添加'}
          </div>
        ) : (
          <ul className="divide-y divide-border/40">
            {filtered.map((item) => (
              <WatchlistRow
                key={item.code}
                item={item}
                quote={mockQuote(item.code)}
                active={selectedCode === item.code}
                onClick={() => selectCode(item.code)}
                onRemove={(e) => {
                  e.stopPropagation();
                  removeItem(item.code);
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
  quote: QuoteSnapshot;
  active: boolean;
  onClick: () => void;
  onRemove: (e: React.MouseEvent) => void;
}

function WatchlistRow({ item, quote, active, onClick, onRemove }: WatchlistRowProps) {
  const isUp = quote.changePct >= 0;
  return (
    <li
      onClick={onClick}
      className={cn(
        'group flex cursor-pointer items-center justify-between gap-2 px-3 py-2 transition-colors',
        active ? 'bg-quantum-blue/15 glow-blue' : 'hover:bg-white/5',
      )}
    >
      <div className="flex min-w-0 flex-1 flex-col">
        <span className="truncate text-xs font-medium text-text-primary">{item.name}</span>
        <span className="font-mono text-[10px] text-text-secondary">{item.code}</span>
      </div>
      <div className="flex flex-col items-end gap-0.5">
        <span className={cn('font-mono text-sm tabular-nums', isUp ? 'color-up' : 'color-down')}>
          {quote.price.toFixed(2)}
        </span>
        <span className={cn('font-mono text-[10px] tabular-nums', isUp ? 'color-up' : 'color-down')}>
          {isUp ? '+' : ''}
          {quote.changePct.toFixed(2)}%
        </span>
      </div>
      <button
        type="button"
        onClick={onRemove}
        className="invisible h-5 w-5 shrink-0 rounded-sm text-text-secondary hover:bg-destructive/20 hover:text-destructive group-hover:visible"
        aria-label={`删除 ${item.name}`}
        title="删除自选"
      >
        <X className="h-3 w-3" />
      </button>
    </li>
  );
}

export default WatchlistPanel;
