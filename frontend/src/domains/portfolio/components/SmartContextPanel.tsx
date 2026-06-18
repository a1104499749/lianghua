/**
 * SmartContextPanel — portfolio 领域 Smart Context（接入真实 API）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §8.5
 *
 * 内容：Position Management Panel
 *   - 持仓概览（总资产/持仓市值/可用资金/总盈亏）
 *   - 最近交易 TOP3（持仓前 3）
 *   - 操作按钮
 *
 * 关键操作：添加到K线叠加 / 模拟下单 / 设置止损
 */

import type { SmartContextProps } from '@shared/config/smartContextRegistry';
import { cn } from '@shared/utils/cn';
import { Loader2, Wallet } from 'lucide-react';
import { usePositions, usePortfolioStatus } from '../hooks';

export const SmartContextPanel: React.FC<SmartContextProps> = ({ symbol, onAction }) => {
  const { data: status, isLoading: statusLoading, error: statusError } = usePortfolioStatus();
  const { data: positions, isLoading: positionsLoading, error: positionsError } = usePositions();

  const topPositions = positions?.slice(0, 3) ?? [];

  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <Wallet className="h-4 w-4 text-quantum-green" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">持仓管理</span>
          <span className="font-mono text-[10px] text-text-secondary">{symbol}</span>
        </div>
      </div>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">持仓概览</span>
          {statusLoading && <Loader2 className="h-3 w-3 animate-spin text-text-secondary" />}
        </div>
        {statusError ? (
          <div className="py-2 text-center text-[10px] text-down">
            加载失败：{statusError instanceof Error ? statusError.message : '未知错误'}
          </div>
        ) : status ? (
          <dl className="grid grid-cols-2 gap-x-2 gap-y-1 font-mono text-[10px]">
            <MetricRow label="总资产" value={`¥${status.total_value.toFixed(0)}`} />
            <MetricRow label="持仓市值" value={`¥${status.market_value.toFixed(0)}`} />
            <MetricRow label="可用资金" value={`¥${status.cash_available.toFixed(0)}`} />
            <MetricRow
              label="总盈亏"
              value={`${status.total_pnl >= 0 ? '+' : ''}¥${status.total_pnl.toFixed(0)}`}
              tone={status.total_pnl >= 0 ? 'up' : 'down'}
            />
          </dl>
        ) : (
          <div className="py-2 text-center text-[10px] text-text-secondary">暂无数据</div>
        )}
      </section>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">最近交易 TOP3</span>
          {positionsLoading && <Loader2 className="h-3 w-3 animate-spin text-text-secondary" />}
        </div>
        {positionsError ? (
          <div className="py-2 text-center text-[10px] text-down">
            加载失败：{positionsError instanceof Error ? positionsError.message : '未知错误'}
          </div>
        ) : topPositions.length > 0 ? (
          <ul className="flex flex-col gap-0.5 font-mono text-[10px]">
            {topPositions.map((p) => (
              <li key={p.code} className="flex items-center justify-between">
                <span className="text-text-primary">{p.code}</span>
                <span className={cn(p.unrealized_pnl >= 0 ? 'color-up' : 'color-down')}>{p.shares} 股</span>
                <span className={cn('tabular-nums', p.unrealized_pnl >= 0 ? 'color-up' : 'color-down')}>
                  {p.unrealized_pnl >= 0 ? '+' : ''}
                  {p.unrealized_pnl_pct.toFixed(2)}%
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <div className="py-2 text-center text-[10px] text-text-secondary">暂无数据</div>
        )}
      </section>

      <div className="flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => onAction?.('add-to-kline-overlay', { symbol, position: true })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-green/50 hover:text-quantum-green"
        >
          + 叠K线
        </button>
        <button
          type="button"
          onClick={() => onAction?.('submit-order', { symbol })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-green/50 hover:text-quantum-green"
        >
          模拟下单
        </button>
        <button
          type="button"
          onClick={() => onAction?.('set-stop-loss', { symbol })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-green/50 hover:text-quantum-green"
        >
          设置止损
        </button>
      </div>
    </div>
  );
};

interface MetricRowProps {
  label: string;
  value: string;
  tone?: 'up' | 'down';
}

const MetricRow: React.FC<MetricRowProps> = ({ label, value, tone }) => (
  <div className="flex items-center justify-between">
    <dt className="text-text-secondary">{label}</dt>
    <dd
      className={cn(
        'tabular-nums',
        tone === 'up' && 'color-up',
        tone === 'down' && 'color-down',
        !tone && 'text-text-primary',
      )}
    >
      {value}
    </dd>
  </div>
);

export default SmartContextPanel;
