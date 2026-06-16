/**
 * SmartContextPanel — strategy 领域 Smart Context（骨架接口）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §8.3
 *
 * 内容：Strategy Monitor Panel
 *   - 当前策略头部（名称/状态/胜率）
 *   - 关键指标（信号数/胜率/最大回撤）
 *   - 最近信号 TOP3
 *   - 操作按钮
 *
 * 关键操作：添加到K线叠加 / 编辑策略 / 订阅告警
 */

import type { SmartContextProps } from '@shared/config/smartContextRegistry';
import { cn } from '@shared/utils/cn';
import { Workflow } from 'lucide-react';

export const SmartContextPanel: React.FC<SmartContextProps> = ({ symbol, onAction }) => {
  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <Workflow className="h-4 w-4 text-quantum-cyan" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">策略监控</span>
          <span className="font-mono text-[10px] text-text-secondary">{symbol}</span>
        </div>
      </div>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">关键指标</h3>
        <dl className="grid grid-cols-2 gap-x-2 gap-y-1 font-mono text-[10px]">
          <MetricRow label="信号数" value="48" />
          <MetricRow label="胜率" value="62%" tone="up" />
          <MetricRow label="最大回撤" value="-8.3%" tone="down" />
          <MetricRow label="夏普" value="1.42" />
        </dl>
      </section>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">最近信号 TOP3</h3>
        <ul className="flex flex-col gap-0.5 font-mono text-[10px]">
          {[
            { time: '2h前', type: '买入', price: '12.45' },
            { time: '1d前', type: '卖出', price: '12.30' },
            { time: '3d前', type: '买入', price: '12.10' },
          ].map((sig) => (
            <li key={sig.time} className="flex items-center justify-between">
              <span className="text-text-secondary">{sig.time}</span>
              <span className={cn(sig.type === '买入' ? 'color-up' : 'color-down')}>{sig.type}</span>
              <span className="tabular-nums text-text-primary">{sig.price}</span>
            </li>
          ))}
        </ul>
      </section>

      <div className="flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => onAction?.('add-to-kline-overlay', { symbol, strategyId: 'ma_cross' })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-cyan/50 hover:text-quantum-cyan"
        >
          + 叠K线
        </button>
        <button
          type="button"
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-cyan/50 hover:text-quantum-cyan"
        >
          编辑策略
        </button>
        <button
          type="button"
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-cyan/50 hover:text-quantum-cyan"
        >
          订阅告警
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
