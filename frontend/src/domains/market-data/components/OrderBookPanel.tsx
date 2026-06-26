/**
 * OrderBookPanel — V5 盘口面板（左侧固定200px）
 *
 * V5布局（从上到下）：
 *   ┌─────────────────────────┐
 *   │ Tab栏: 五档 | 大单 | 分价 ▼ │
 *   ├─────────────────────────┤
 *   │ Tab内容区（flex:1）       │
 *   │  五档：卖5→卖1 | 现价 | 买1→买5 │
 *   │  大单：时间|方向|价格|手数|金额 │
 *   │  分价：价格|成交量|量条|买卖比 │
 *   ├─────────────────────────┤
 *   │ 快速交易：[数量] [买] [卖]  │
 *   ├─────────────────────────┤
 *   │ 分时成交列表（flex:1）     │
 *   └─────────────────────────┘
 *
 * 参考: QuantTerminal Pro V5 HTML
 */

import { useRealtimeOrderbookApiV1MarketDataRealtimeOrderbookCodeGet } from '@infrastructure/api/generated/lianghuaQuantAPI';
import { useMarketDataSnapshot } from '@domains/market-data/hooks/useMarketDataSnapshot';
import { cn } from '@shared/utils/cn';
import { ChevronRight } from 'lucide-react';
import React, { useMemo, useState } from 'react';

export interface OrderBookPanelProps {
  symbol: string;
  className?: string;
}

type OrderBookTab = 'book' | 'bigorder' | 'pricelevel';

export const OrderBookPanel: React.FC<OrderBookPanelProps> = ({ symbol, className }) => {
  const [activeTab, setActiveTab] = useState<OrderBookTab>('book');
  const [collapsed, setCollapsed] = useState(false);
  const [tradeQty, setTradeQty] = useState(100);

  // 五档盘口数据
  const { data: orderbookData } = useRealtimeOrderbookApiV1MarketDataRealtimeOrderbookCodeGet(
    symbol,
    { query: { refetchInterval: 3000, retry: 1 } },
  );

  // 实时行情快照（获取当前价、昨收价）
  const { getQuote } = useMarketDataSnapshot(symbol ? [symbol] : []);
  const quote = symbol ? getQuote(symbol) : null;
  const currentPrice = quote?.price ?? 0;
  const prevClose = quote?.prevClose ?? 0;
  const isUp = currentPrice >= prevClose;

  const orderbook = (orderbookData as { bid?: { price: number; volume: number }[]; ask?: { price: number; volume: number }[] } | undefined) ?? {};
  const bids = orderbook.bid ?? [];
  const asks = orderbook.ask ?? [];

  // 计算最大量用于背景条宽度
  const maxVol = useMemo(() => Math.max(
    ...bids.slice(0, 5).map((b) => b.volume ?? 0),
    ...asks.slice(0, 5).map((a) => a.volume ?? 0),
    1,
  ), [bids, asks]);

  if (collapsed) {
    return (
      <div
        className={cn(
          'flex w-8 flex-shrink-0 flex-col items-center border-r border-border bg-bg-surface py-2',
          className,
        )}
      >
        <button
          onClick={() => setCollapsed(false)}
          className="flex h-6 w-6 items-center justify-center rounded text-text-tertiary transition-colors hover:bg-accent/10 hover:text-accent"
          title="展开盘口"
        >
          <ChevronRight className="h-3.5 w-3.5" />
        </button>
      </div>
    );
  }

  return (
    <div
      className={cn(
        'flex w-[200px] flex-shrink-0 flex-col overflow-hidden border-r border-border bg-bg-surface font-mono text-[10px]',
        className,
      )}
    >
      {/* Tab 栏 */}
      <div className="flex shrink-0 items-center border-b border-border bg-accent/[0.06] px-1.5 pt-1">
        <ObTab active={activeTab === 'book'} onClick={() => setActiveTab('book')}>五档</ObTab>
        <ObTab active={activeTab === 'bigorder'} onClick={() => setActiveTab('bigorder')}>大单</ObTab>
        <ObTab active={activeTab === 'pricelevel'} onClick={() => setActiveTab('pricelevel')}>分价</ObTab>
        <button
          onClick={() => setCollapsed(true)}
          className="ml-auto flex h-5 w-5 items-center justify-center pb-0.5 text-text-tertiary transition-colors hover:text-accent"
          title="折叠盘口"
        >
          ▼
        </button>
      </div>

      {/* Tab 内容区 */}
      <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
        {activeTab === 'book' && (
          <OrderBookContent
            asks={asks.slice(0, 5).reverse()}
            bids={bids.slice(0, 5)}
            currentPrice={currentPrice}
            maxVol={maxVol}
            isUp={isUp}
          />
        )}

        {activeTab === 'bigorder' && <BigOrderPanel />}

        {activeTab === 'pricelevel' && <PriceLevelPanel />}
      </div>

      {/* 快速交易栏 */}
      <div className="flex shrink-0 gap-1 border-t border-border p-1">
        <input
          type="number"
          value={tradeQty}
          onChange={(e) => setTradeQty(Number(e.target.value))}
          className="h-[22px] w-14 flex-shrink-0 rounded border border-border bg-bg-elevated px-1 text-center text-[10px] tabular-nums text-text-primary outline-none focus:border-accent"
        />
        <button className="h-[22px] flex-1 rounded bg-up/90 text-[11px] font-semibold text-white transition-colors hover:bg-up">
          买
        </button>
        <button className="h-[22px] flex-1 rounded bg-down/90 text-[11px] font-semibold text-white transition-colors hover:bg-down">
          卖
        </button>
      </div>

      {/* 分时成交列表 */}
      <TradeListPanel />
    </div>
  );
};

// ─── Tab 按钮 ──────────────────────────────────────────────
interface ObTabProps {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}

const ObTab: React.FC<ObTabProps> = ({ active, onClick, children }) => (
  <button
    onClick={onClick}
    className={cn(
      'flex-1 py-1 text-[11px] transition-colors',
      active
        ? 'border-b-2 border-accent bg-accent/[0.06] font-semibold text-accent'
        : 'border-b-2 border-transparent text-text-tertiary hover:text-text-secondary',
    )}
  >
    {children}
  </button>
);

// ─── 五档盘口内容 ─────────────────────────────────────────
interface ObContentProps {
  asks: { price: number; volume: number }[];
  bids: { price: number; volume: number }[];
  currentPrice: number;
  maxVol: number;
  isUp: boolean;
}

const OrderBookContent: React.FC<ObContentProps> = ({ asks, bids, currentPrice, maxVol, isUp }) => {
  return (
    <>
      {/* 卖盘（卖5→卖1，倒序显示） */}
      <div className="flex shrink-0 flex-col px-1 py-0.5">
        {asks.length > 0 ? asks.map((item, i) => {
          const level = 5 - i;
          const volPct = maxVol > 0 ? (item.volume ?? 0) / maxVol : 0;
          return (
            <ObRow key={`ask-${level}`} label={`卖${level}`} price={item.price} volume={item.volume} side="ask" volPct={volPct} />
          );
        }) : (
          <div className="py-2 text-center text-text-tertiary">--</div>
        )}
      </div>

      {/* 最新价 / 价差行 */}
      <div className="flex shrink-0 items-center justify-center gap-2 border-y border-border/60 bg-bg-base/40 px-2 py-1">
        <span className={cn('text-[14px] font-bold tabular-nums', isUp ? 'text-up' : 'text-down')}>
          {currentPrice > 0 ? currentPrice.toFixed(2) : '--'}
        </span>
      </div>

      {/* 买盘（买1→买5） */}
      <div className="flex shrink-0 flex-col px-1 py-0.5">
        {bids.length > 0 ? bids.map((item, i) => {
          const level = i + 1;
          const volPct = maxVol > 0 ? (item.volume ?? 0) / maxVol : 0;
          return (
            <ObRow key={`bid-${level}`} label={`买${level}`} price={item.price} volume={item.volume} side="bid" volPct={volPct} />
          );
        }) : (
          <div className="py-2 text-center text-text-tertiary">--</div>
        )}
      </div>
    </>
  );
};

// ─── 盘口行（档位|价格|手数+右侧量条）──────────────────────
interface ObRowProps {
  label: string;
  price: number;
  volume: number;
  side: 'bid' | 'ask';
  volPct: number;
}

const ObRow: React.FC<ObRowProps> = ({ label, price, volume, side, volPct }) => {
  const isBid = side === 'bid';
  return (
    <div className="relative grid grid-cols-[28px_1fr_36px] items-center py-[2px]">
      {/* 量能背景条（从右往左） */}
      <div
        className={cn('absolute right-0 top-0 h-full opacity-[0.12]', isBid ? 'bg-up' : 'bg-down')}
        style={{ width: `${volPct * 100}%` }}
      />
      <span className="relative z-10 text-[9px] text-text-tertiary">{label}</span>
      <span className={cn('relative z-10 text-center font-medium tabular-nums', isBid ? 'text-up' : 'text-down')}>
        {price.toFixed(2)}
      </span>
      <span className="relative z-10 text-right tabular-nums text-text-secondary">
        {formatHand(volume)}
      </span>
    </div>
  );
};

// ─── 大单追踪面板 ─────────────────────────────────────────
// v3.9（P1-4）：移除 Mock 数据，改为空态占位（待实时大单 API 接入）
const BigOrderPanel: React.FC = () => {
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {/* 表头 */}
      <div className="grid shrink-0 grid-cols-[52px_28px_40px_36px_1fr] gap-0.5 border-b border-border/40 px-1 py-0.5 text-[9px] text-text-tertiary">
        <span>时间</span>
        <span className="text-center">方向</span>
        <span className="text-right">价格</span>
        <span className="text-right">手数</span>
        <span className="text-right">金额</span>
      </div>
      {/* 空态 */}
      <div className="flex flex-1 flex-col items-center justify-center gap-1 px-2 py-6 text-center">
        <span className="text-[10px] text-text-tertiary">暂无大单数据</span>
        <span className="text-[9px] text-text-muted">待接入实时大单 API</span>
      </div>
    </div>
  );
};

// ─── 分价表面板 ─────────────────────────────────────────
// v3.9（P1-4）：移除 Mock 数据，改为空态占位（待分价成交量 API 接入）
const PriceLevelPanel: React.FC = () => {
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {/* 表头 */}
      <div className="grid shrink-0 grid-cols-[48px_42px_1fr_32px] gap-0.5 border-b border-border/40 px-1 py-0.5 text-[9px] text-text-tertiary">
        <span>价格</span>
        <span className="text-right">成交量</span>
        <span className="text-center">占比</span>
        <span className="text-right">买卖比</span>
      </div>
      {/* 空态 */}
      <div className="flex flex-1 flex-col items-center justify-center gap-1 px-2 py-6 text-center">
        <span className="text-[10px] text-text-tertiary">暂无分价数据</span>
        <span className="text-[9px] text-text-muted">待接入分价成交量 API</span>
      </div>
    </div>
  );
};

// ─── 分时成交面板 ──────────────────────────────────────────
/**
 * TradeListPanel — 分时成交列表（盘口下方，占据剩余空间）
 *
 * v3.9（P1-4）：移除 Mock 数据，改为空态占位（待分时成交 API 接入）
 */
const TradeListPanel: React.FC = () => {
  return (
    <div className="flex min-h-0 flex-1 flex-col border-t border-border bg-bg-base/50">
      {/* 头部 */}
      <div className="flex shrink-0 items-center justify-between border-b border-border/40 px-2 py-1">
        <span className="text-[11px] font-semibold text-text-secondary">分时成交</span>
        <span className="text-[9px] text-text-tertiary">0 笔</span>
      </div>

      {/* 列标题 */}
      <div className="grid shrink-0 grid-cols-[38px_46px_48px_44px_auto] gap-0 border-b border-border/20 px-2 py-0.5 text-[9px] text-text-tertiary">
        <span>时间</span>
        <span className="text-right">价格</span>
        <span className="text-right">手数</span>
        <span className="text-right">金额</span>
        <span />
      </div>

      {/* 空态 */}
      <div className="flex flex-1 flex-col items-center justify-center gap-1 px-2 py-4 text-center">
        <span className="text-[10px] text-text-tertiary">暂无成交数据</span>
        <span className="text-[9px] text-text-muted">待接入分时成交 API</span>
      </div>
    </div>
  );
};

// ─── 工具函数 ──────────────────────────────────────────────
/** 格式化为手数 */
function formatHand(v: number): string {
  if (v >= 10000) return `${(v / 10000).toFixed(1)}万`;
  if (v >= 1000) return `${(v / 1000).toFixed(1)}k`;
  return `${v}`;
}

export default OrderBookPanel;
