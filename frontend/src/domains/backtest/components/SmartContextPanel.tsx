/**
 * SmartContextPanel — backtest 领域 Smart Context（骨架接口）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §8.4
 *
 * 内容：Backtest Result Panel
 *   - 最近回测头部（策略/区间/收益）
 *   - 关键指标（年化/夏普/最大回撤/胜率）
 *   - 月度收益 mini
 *   - 操作按钮
 *
 * 关键操作：添加到K线叠加 / 重新回测 / 导出报告
 */

import type { SmartContextProps } from '@shared/config/smartContextRegistry';
import { cn } from '@shared/utils/cn';
import { History } from 'lucide-react';

export const SmartContextPanel: React.FC<SmartContextProps> = ({ symbol, onAction }) => {
  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <History className="h-4 w-4 text-quantum-blue" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">回测结果</span>
          <span className="font-mono text-[10px] text-text-secondary">{symbol}</span>
        </div>
      </div>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">关键指标</h3>
        <dl className="grid grid-cols-2 gap-x-2 gap-y-1 font-mono text-[10px]">
          <MetricRow label="年化收益" value="32.0%" tone="up" />
          <MetricRow label="夏普" value="1.42" />
          <MetricRow label="最大回撤" value="-8.3%" tone="down" />
          <MetricRow label="胜率" value="62%" tone="up" />
        </dl>
      </section>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">月度收益</h3>
        <div className="grid grid-cols-6 gap-0.5 font-mono text-[9px]">
          {[0.03, -0.01, 0.05, 0.02, -0.03, 0.04, 0.01, -0.02, 0.06, 0.03, -0.01, 0.02].map((m, i) => (
            <div
              key={i}
              className={cn(
                'flex h-5 items-center justify-center rounded',
                m >= 0 ? 'bg-up/20 text-up' : 'bg-down/20 text-down',
              )}
            >
              {m >= 0 ? '+' : ''}
              {(m * 100).toFixed(0)}
            </div>
          ))}
        </div>
      </section>

      <div className="flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => onAction?.('add-to-kline-overlay', { symbol, backtestId: 'bt_001' })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-blue/50 hover:text-quantum-blue"
        >
          + 叠K线
        </button>
        <button
          type="button"
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-blue/50 hover:text-quantum-blue"
        >
          重新回测
        </button>
        <button
          type="button"
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-blue/50 hover:text-quantum-blue"
        >
          导出报告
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
