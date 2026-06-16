/**
 * SmartContextPanel — portfolio 领域 Smart Context（骨架接口）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §8.5
 *
 * 内容：Position Management Panel
 *   - 当前股票持仓头部（代码/数量/成本/盈亏）
 *   - 资金占比 / 集中度
 *   - 最近交易 TOP3
 *   - 操作按钮
 *
 * 关键操作：添加到K线叠加 / 模拟下单 / 设置止损
 */

import type { SmartContextProps } from '@shared/config/smartContextRegistry';
import { cn } from '@shared/utils/cn';
import { Wallet } from 'lucide-react';

export const SmartContextPanel: React.FC<SmartContextProps> = ({ symbol, onAction }) => {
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
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">持仓概览</h3>
        <dl className="grid grid-cols-2 gap-x-2 gap-y-1 font-mono text-[10px]">
          <MetricRow label="持仓数量" value="100 股" />
          <MetricRow label="成本价" value="¥168.00" />
          <MetricRow label="当前价" value="¥175.00" />
          <MetricRow label="盈亏" value="+4.20%" tone="up" />
          <MetricRow label="市值" value="¥17,500" />
          <MetricRow label="仓位占比" value="3.87%" />
        </dl>
      </section>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">最近交易</h3>
        <ul className="flex flex-col gap-0.5 font-mono text-[10px]">
          {[
            { time: '2d前', type: '买入', qty: 100, price: '168.00' },
            { time: '5d前', type: '卖出', qty: 50, price: '165.20' },
            { time: '10d前', type: '买入', qty: 150, price: '162.50' },
          ].map((t) => (
            <li key={t.time} className="flex items-center justify-between">
              <span className="text-text-secondary">{t.time}</span>
              <span className={cn(t.type === '买入' ? 'color-up' : 'color-down')}>
                {t.type} {t.qty}
              </span>
              <span className="tabular-nums text-text-primary">@{t.price}</span>
            </li>
          ))}
        </ul>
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
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-green/50 hover:text-quantum-green"
        >
          模拟下单
        </button>
        <button
          type="button"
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
