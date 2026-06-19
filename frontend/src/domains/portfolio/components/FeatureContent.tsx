/**
 * FeatureContent — portfolio 领域 FeatureContent
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §9.5
 *
 * 内容：持仓与资金面板
 *   - 资金账户（可用/冻结/总资产/持仓数）
 *   - 持仓列表（代码/数量/成本/市值/盈亏）
 *   - 模拟下单（买入/卖出表单）
 *   - 交易记录（TradesPanel）
 *   - 快照（StockSnapshot）
 *
 * 数据层：usePortfolioStatus + usePositions + useSubmitOrder
 */

import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { cn } from '@shared/utils/cn';
import { BarChart3, ListOrdered, Loader2, Wallet, Zap } from 'lucide-react';
import { useMemo, useState } from 'react';
import { usePositions, usePortfolioStatus, useSubmitOrder } from '../hooks';
import { StockSnapshot } from './StockSnapshot';
import { TradesPanel } from './TradesPanel';

type PortfolioTab = 'overview' | 'trades' | 'snapshot';

export const FeatureContent: React.FC<FeatureContentProps> = ({ symbol }) => {
  const [activeTab, setActiveTab] = useState<PortfolioTab>('overview');
  const [orderSide, setOrderSide] = useState<'buy' | 'sell'>('buy');
  const [orderPrice, setOrderPrice] = useState(0);
  const [orderShares, setOrderShares] = useState(100);

  // 数据层
  const { data: status, isLoading: statusLoading, error: statusError } = usePortfolioStatus();
  const { data: positions, isLoading: positionsLoading, error: positionsError } = usePositions();
  const submitOrderMutation = useSubmitOrder();

  // 格式化金额
  const fmtMoney = (v: number) => {
    if (!Number.isFinite(v)) return '¥0';
    if (Math.abs(v) >= 10000) return `¥${(v / 10000).toFixed(2)}万`;
    return `¥${v.toFixed(2)}`;
  };
  const fmtPct = (v: number) => `${v >= 0 ? '+' : ''}${(v * 100).toFixed(2)}%`;

  // 资金账户卡片
  const accountCards = useMemo(() => {
    if (!status) return null;
    return [
      { label: '可用', value: fmtMoney(status.cash_available), positive: true },
      { label: '冻结', value: fmtMoney(status.cash_frozen), positive: false },
      { label: '总资产', value: fmtMoney(status.total_value), positive: true },
      { label: '持仓数', value: String(status.position_count), positive: true },
      { label: '市值', value: fmtMoney(status.market_value), positive: true },
      { label: '总盈亏', value: fmtMoney(status.total_pnl), positive: status.total_pnl >= 0 },
    ];
  }, [status]);

  // 提交订单
  const handleSubmitOrder = () => {
    if (!symbol || orderPrice <= 0 || orderShares <= 0) return;
    submitOrderMutation.mutate({
      code: symbol,
      side: orderSide,
      shares: orderShares,
      price: orderPrice,
      order_type: 'limit',
    });
  };

  const tabs = [
    { key: 'overview', label: '总览', icon: Wallet },
    { key: 'trades', label: '交易记录', icon: ListOrdered },
    { key: 'snapshot', label: '快照', icon: BarChart3 },
  ] as const;

  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center justify-between rounded-md border border-border bg-deep-space/40 p-2">
        <div className="flex items-center gap-2">
          <Wallet className="h-4 w-4 text-quantum-green" />
          <div className="flex flex-col">
            <span className="font-display text-xs font-semibold">持仓与资金</span>
            <span className="font-mono text-[10px] text-text-secondary">
              选中：{symbol} · {positions?.length ?? 0} 持仓
            </span>
          </div>
        </div>
        <div className="flex items-center gap-1">
          {tabs.map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.key}
                type="button"
                onClick={() => setActiveTab(t.key)}
                className={cn(
                  'flex items-center gap-1 rounded px-2 py-1 text-[10px] font-medium transition-colors',
                  activeTab === t.key
                    ? 'bg-quantum-green/10 text-quantum-green'
                    : 'text-text-secondary hover:bg-white/5 hover:text-text-primary',
                )}
              >
                <Icon className="h-3 w-3" />
                {t.label}
              </button>
            );
          })}
        </div>
      </div>

      {activeTab === 'overview' && (
        <>
          {/* 资金账户 */}
          <section className="rounded-md border border-border bg-deep-space/40 p-2">
            <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
              <span className="font-display text-[10px] font-semibold text-text-secondary">资金账户</span>
              {statusLoading && <Loader2 className="h-3 w-3 animate-spin text-text-secondary" />}
            </div>
            {statusError ? (
              <div className="py-2 text-center text-[10px] text-down">
                加载失败：{statusError instanceof Error ? statusError.message : '未知错误'}
              </div>
            ) : accountCards ? (
              <div className="grid grid-cols-3 gap-1.5 font-mono text-[10px]">
                {accountCards.map((c) => (
                  <div key={c.label} className="flex flex-col rounded bg-deep-space-2/40 px-1.5 py-1">
                    <span className="text-[9px] text-text-secondary">{c.label}</span>
                    <span className={cn('tabular-nums', c.positive ? 'text-up' : 'text-down')}>{c.value}</span>
                  </div>
                ))}
              </div>
            ) : null}
          </section>

          {/* 持仓列表 */}
          <section className="rounded-md border border-border bg-deep-space/40 p-2">
            <div className="mb-1.5 flex items-center justify-between border-b border-border pb-1">
              <span className="font-display text-[10px] font-semibold text-text-secondary">持仓列表</span>
              <span className="font-mono text-[9px] text-text-secondary">
                {positions?.length ?? 0} 个
              </span>
            </div>

            {positionsLoading ? (
              <div className="flex items-center justify-center py-4 text-text-secondary">
                <Loader2 className="mr-1.5 h-3 w-3 animate-spin" />
                <span className="text-[10px]">加载持仓...</span>
              </div>
            ) : positionsError ? (
              <div className="py-4 text-center text-[10px] text-down">
                加载失败：{positionsError instanceof Error ? positionsError.message : '未知错误'}
              </div>
            ) : !positions || positions.length === 0 ? (
              <div className="py-4 text-center text-[10px] text-text-secondary">暂无持仓</div>
            ) : (
              <div className="flex max-h-48 flex-col gap-1 overflow-y-auto">
                {positions.map((p) => (
                  <div
                    key={p.code}
                    className={cn(
                      'flex flex-col gap-0.5 rounded bg-deep-space-2/40 px-2 py-1 font-mono text-[10px]',
                      p.code === symbol && 'border border-quantum-green/40',
                    )}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-text-primary">{p.name || p.code}</span>
                      <span className="text-text-secondary">{p.shares}股</span>
                      <span className={cn(p.unrealized_pnl >= 0 ? 'text-up' : 'text-down')}>
                        {fmtPct(p.unrealized_pnl_pct)}
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-[9px] text-text-secondary">
                      <span>成本 @{p.entry_price.toFixed(2)}</span>
                      <span>现价 @{p.current_price.toFixed(2)}</span>
                      <span>市值 {fmtMoney(p.market_value)}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* 模拟下单 */}
          {symbol && (
            <section className="rounded-md border border-border bg-deep-space/40 p-2">
              <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">
                模拟下单 · {symbol}
              </h3>
              <div className="flex flex-col gap-1.5 font-mono text-[10px]">
                <div className="flex gap-1">
                  <button
                    type="button"
                    onClick={() => setOrderSide('buy')}
                    className={cn(
                      'flex-1 rounded border px-2 py-0.5 transition-colors',
                      orderSide === 'buy'
                        ? 'border-up/40 bg-up/10 text-up'
                        : 'border-border text-text-secondary hover:text-up',
                    )}
                  >
                    买入
                  </button>
                  <button
                    type="button"
                    onClick={() => setOrderSide('sell')}
                    className={cn(
                      'flex-1 rounded border px-2 py-0.5 transition-colors',
                      orderSide === 'sell'
                        ? 'border-down/40 bg-down/10 text-down'
                        : 'border-border text-text-secondary hover:text-down',
                    )}
                  >
                    卖出
                  </button>
                </div>
                <label className="flex items-center justify-between gap-2">
                  <span className="text-text-secondary">价格</span>
                  <input
                    type="number"
                    value={orderPrice}
                    onChange={(e) => setOrderPrice(Number(e.target.value) || 0)}
                    className="w-32 rounded border border-border bg-deep-space-2/60 px-1.5 py-0.5 text-text-primary focus:border-quantum-green/50 focus:outline-none"
                    step={0.01}
                    min={0}
                  />
                </label>
                <label className="flex items-center justify-between gap-2">
                  <span className="text-text-secondary">数量</span>
                  <input
                    type="number"
                    value={orderShares}
                    onChange={(e) => setOrderShares(Number(e.target.value) || 0)}
                    className="w-32 rounded border border-border bg-deep-space-2/60 px-1.5 py-0.5 text-text-primary focus:border-quantum-green/50 focus:outline-none"
                    step={100}
                    min={0}
                  />
                </label>
                <button
                  type="button"
                  onClick={handleSubmitOrder}
                  disabled={submitOrderMutation.isPending || orderPrice <= 0 || orderShares <= 0}
                  className={cn(
                    'mt-1 flex w-full items-center justify-center gap-1 rounded border px-2 py-1 text-[10px] font-semibold transition-colors disabled:opacity-50',
                    orderSide === 'buy'
                      ? 'border-up/40 bg-up/10 text-up hover:bg-up/20'
                      : 'border-down/40 bg-down/10 text-down hover:bg-down/20',
                  )}
                >
                  {submitOrderMutation.isPending && <Loader2 className="h-3 w-3 animate-spin" />}
                  {orderSide === 'buy' ? '提交买单' : '提交卖单'}
                </button>
              </div>
            </section>
          )}

          {/* 批量操作 */}
          <div className="flex flex-wrap gap-1.5">
            {['一键调仓', '导出持仓', '资金流水', '历史成交'].map((op) => (
              <button
                key={op}
                type="button"
                className="h-auto rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-green/50 hover:text-quantum-green"
              >
                {op}
              </button>
            ))}
          </div>
        </>
      )}

      {activeTab === 'trades' && <TradesPanel className="min-h-80" />}

      {activeTab === 'snapshot' && symbol && (
        <section className="rounded-md border border-border bg-deep-space/40 p-2">
          <div className="mb-2 flex items-center gap-2 border-b border-border pb-1">
            <Zap className="h-3.5 w-3.5 text-quantum-blue-light" />
            <span className="font-display text-[10px] font-semibold text-text-secondary">行情快照</span>
          </div>
          <StockSnapshot code={symbol} />
        </section>
      )}
    </div>
  );
};

export default FeatureContent