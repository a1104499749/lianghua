/**
 * OrderPanel — 快速交易面板 (右栏)
 *
 * 依据 docs/ui/06_UI设计方案_Quant_Terminal_Pro.md §5.1
 *   - 玻璃态设计，悬浮在 K 线图右方
 *   - 真实对接后端 portfolio application service
 *     (POST /api/v1/portfolio/orders/submit)
 *   - 显示资金 / 持仓 / 最近成交（从 GET /api/v1/portfolio/* 拉取）
 */

import { GlassPanel } from '@shared/components/quantum';
import { Badge, Button, Input } from '@shared/components/ui';
import { cn } from '@shared/utils/cn';
import { formatNumber } from '@shared/utils/format';
import { ArrowDownUp, ChevronDown, Loader2, Minus, Plus, Wallet } from 'lucide-react';
import { useState } from 'react';
import { useOrders, usePortfolioStatus, useSubmitOrder } from '../hooks/usePortfolioHooks';
import { useWatchlistStore } from '../store/useWatchlistStore';

export interface OrderPanelProps {
  className?: string;
}

const MOCK_BOOK: { price: number; volume: number; side: 'BID' | 'ASK' }[] = [
  { price: 12.46, volume: 12300, side: 'ASK' },
  { price: 12.45, volume: 8900, side: 'ASK' },
  { price: 12.44, volume: 15600, side: 'ASK' },
  { price: 12.43, volume: 6200, side: 'ASK' },
  { price: 12.42, volume: 22100, side: 'ASK' },
  { price: 12.41, volume: 9100, side: 'BID' },
  { price: 12.4, volume: 18600, side: 'BID' },
  { price: 12.39, volume: 4500, side: 'BID' },
  { price: 12.38, volume: 14200, side: 'BID' },
  { price: 12.37, volume: 7700, side: 'BID' },
];

export function OrderPanel({ className }: OrderPanelProps) {
  const selectedCode = useWatchlistStore((s) => s.selectedCode);
  const items = useWatchlistStore((s) => s.items);
  const currentItem = items.find((i) => i.code === selectedCode);

  const [side, setSide] = useState<'BUY' | 'SELL'>('BUY');
  const [price, setPrice] = useState('12.42');
  const [quantity, setQuantity] = useState('100');

  const status = usePortfolioStatus();
  const orders = useOrders({ limit: 10 });
  const submit = useSubmitOrder();

  const submitOrder = () => {
    if (!currentItem) return;
    const p = Number(price);
    const q = Number(quantity);
    if (!Number.isFinite(p) || p <= 0 || !Number.isFinite(q) || q <= 0) return;
    submit.mutate({
      code: currentItem.code,
      side: side === 'BUY' ? 'buy' : 'sell',
      shares: q,
      price: p,
      order_type: 'limit',
    });
  };

  return (
    <GlassPanel intensity="strong" className={cn('flex h-full w-full flex-col overflow-hidden', className)}>
      {/* Header */}
      <div className="flex shrink-0 items-center justify-between border-b border-white/10 px-3 py-2">
        <div className="flex items-center gap-1.5">
          <Wallet className="h-3.5 w-3.5 text-quantum-blue-light" />
          <span className="font-display text-sm font-semibold">快速交易</span>
        </div>
        <Badge variant="success" className="font-mono text-[10px]">
          {status.isLoading ? (
            <Loader2 className="h-3 w-3 animate-spin" />
          ) : status.isError ? (
            <span>--</span>
          ) : (
            <span className="font-mono">¥{formatNumber(status.data?.cash_total ?? 0, 0)}</span>
          )}
        </Badge>
      </div>

      {/* BUY / SELL toggle */}
      <div className="shrink-0 px-3 py-2">
        <div className="grid grid-cols-2 gap-1 rounded-md bg-deep-space/60 p-0.5">
          <button
            type="button"
            onClick={() => setSide('BUY')}
            className={cn(
              'h-7 rounded-sm font-display text-xs font-semibold transition-all',
              side === 'BUY'
                ? 'bg-quantum-loss/30 text-quantum-loss shadow-[0_0_10px_rgba(255,82,82,0.3)]'
                : 'text-text-secondary hover:text-text-primary',
            )}
          >
            买入
          </button>
          <button
            type="button"
            onClick={() => setSide('SELL')}
            className={cn(
              'h-7 rounded-sm font-display text-xs font-semibold transition-all',
              side === 'SELL'
                ? 'bg-quantum-growth/30 text-quantum-growth shadow-[0_0_10px_rgba(0,200,83,0.3)]'
                : 'text-text-secondary hover:text-text-primary',
            )}
          >
            卖出
          </button>
        </div>
      </div>

      {/* Stock picker */}
      <div className="shrink-0 px-3 pb-2">
        <label className="text-[10px] text-text-secondary">代码</label>
        <div className="mt-0.5 flex h-8 items-center gap-1 rounded-md border border-input bg-background/50 px-2 font-mono text-xs">
          {currentItem ? (
            <>
              <span className="flex-1 truncate">{currentItem.code}</span>
              <span className="truncate text-text-secondary">{currentItem.name}</span>
            </>
          ) : (
            <span className="text-text-secondary">未选择</span>
          )}
          <ChevronDown className="h-3 w-3 text-text-secondary" />
        </div>
      </div>

      {/* Order form */}
      <div className="shrink-0 grid grid-cols-2 gap-2 px-3 pb-2">
        <div>
          <label className="text-[10px] text-text-secondary">价格</label>
          <Input
            value={price}
            onChange={(e) => setPrice(e.target.value)}
            className="mt-0.5 h-8 font-mono text-xs"
            type="number"
            step="0.01"
          />
        </div>
        <div>
          <label className="text-[10px] text-text-secondary">数量</label>
          <Input
            value={quantity}
            onChange={(e) => setQuantity(e.target.value)}
            className="mt-0.5 h-8 font-mono text-xs"
            type="number"
            step="100"
          />
        </div>
      </div>

      {/* Quick qty adjust */}
      <div className="shrink-0 flex items-center justify-between gap-1 px-3 pb-2">
        <div className="flex gap-1">
          {[100, 200, 500, 1000].map((n) => (
            <button
              key={n}
              type="button"
              onClick={() => setQuantity(String(n))}
              className="h-6 rounded-sm border border-border bg-background/30 px-2 font-mono text-[10px] text-text-secondary hover:border-quantum-blue hover:text-quantum-blue-light"
            >
              {n}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-0.5">
          <button
            type="button"
            onClick={() => setQuantity((q) => String(Math.max(0, Number(q) - 100)))}
            className="flex h-6 w-6 items-center justify-center rounded-sm border border-border text-text-secondary hover:border-quantum-blue hover:text-quantum-blue-light"
            aria-label="减 100"
          >
            <Minus className="h-3 w-3" />
          </button>
          <button
            type="button"
            onClick={() => setQuantity((q) => String(Number(q) + 100))}
            className="flex h-6 w-6 items-center justify-center rounded-sm border border-border text-text-secondary hover:border-quantum-blue hover:text-quantum-blue-light"
            aria-label="加 100"
          >
            <Plus className="h-3 w-3" />
          </button>
        </div>
      </div>

      {/* Submit */}
      <div className="shrink-0 px-3 pb-2">
        <Button
          variant={side === 'BUY' ? 'destructive' : 'default'}
          className="w-full font-display"
          onClick={submitOrder}
          disabled={submit.isPending || !currentItem}
        >
          {submit.isPending ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <ArrowDownUp className="h-3.5 w-3.5" />
          )}
          {side === 'BUY' ? '买入' : '卖出'} {quantity} @ ¥{price}
        </Button>
        {submit.isError && <p className="mt-1 font-mono text-[10px] text-destructive">{submit.error.message}</p>}
        {submit.data && submit.data.status === 'rejected' && (
          <p className="mt-1 font-mono text-[10px] text-yellow-500">订单被拒：{submit.data.reason}</p>
        )}
        {submit.data && submit.data.status === 'submitted' && (
          <p className="mt-1 font-mono text-[10px] text-quantum-growth">订单已提交：{submit.data.order_id}</p>
        )}
      </div>

      {/* Order book (mock - 待后端 quote 接口) */}
      <div className="shrink-0 border-t border-white/10 px-3 py-2">
        <div className="mb-1 flex items-center justify-between text-[10px] text-text-secondary">
          <span>盘口 (mock)</span>
          <span className="font-mono">价/量</span>
        </div>
        <ul className="space-y-0.5 font-mono text-[11px]">
          {MOCK_BOOK.slice(0, 5).map((b, i) => (
            <li key={`a${i}`} className="flex items-center justify-between text-quantum-loss">
              <span>{b.price.toFixed(2)}</span>
              <span className="tabular-nums">{b.volume.toLocaleString()}</span>
            </li>
          ))}
          <li className="my-1 h-px bg-white/10" />
          {MOCK_BOOK.slice(5).map((b, i) => (
            <li key={`b${i}`} className="flex items-center justify-between text-quantum-growth">
              <span>{b.price.toFixed(2)}</span>
              <span className="tabular-nums">{b.volume.toLocaleString()}</span>
            </li>
          ))}
        </ul>
      </div>

      {/* Recent orders from backend */}
      <div className="flex-1 overflow-y-auto border-t border-white/10 scrollbar-thin">
        <div className="sticky top-0 flex items-center justify-between bg-deep-space/30 px-3 py-1.5 text-[10px] text-text-secondary backdrop-blur">
          <span>最近订单 (后端)</span>
          <span>{orders.data?.count ?? 0}</span>
        </div>
        {orders.isLoading ? (
          <div className="flex items-center justify-center py-6">
            <Loader2 className="h-3 w-3 animate-spin text-text-secondary" />
          </div>
        ) : orders.isError ? (
          <div className="px-3 py-6 text-center text-[10px] text-text-secondary">后端未连接</div>
        ) : (orders.data?.orders ?? []).length === 0 ? (
          <div className="px-3 py-6 text-center text-[10px] text-text-secondary">暂无订单</div>
        ) : (
          <ul className="divide-y divide-white/5">
            {(orders.data?.orders ?? []).slice(0, 10).map((o) => (
              <li key={o.order_id} className="flex items-center justify-between px-3 py-1.5 font-mono text-[11px]">
                <span className={cn('font-semibold', o.side === 'buy' ? 'text-quantum-loss' : 'text-quantum-growth')}>
                  {o.side === 'buy' ? '买' : '卖'}
                </span>
                <span className="flex-1 truncate px-1.5 text-text-secondary">{o.code}</span>
                <span className="tabular-nums">{o.price.toFixed(2)}</span>
                <span className="ml-1.5 w-12 text-right tabular-nums">{o.shares}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </GlassPanel>
  );
}

export default OrderPanel;
