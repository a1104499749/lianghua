/**
 * SmartContextPanel — risk 领域 Smart Context（骨架接口）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §8.8
 *
 * 内容：Risk Dashboard
 *   - 当前股票风险头部（综合评级/最大回撤）
 *   - 关键指标（VaR/夏普/Beta/波动率）
 *   - 风险预警 TOP3
 *   - 操作按钮
 *
 * 关键操作：添加到K线叠加 / 设置止损 / 触发告警
 */

import type { SmartContextProps } from '@shared/config/smartContextRegistry';
import { cn } from '@shared/utils/cn';
import { ShieldAlert } from 'lucide-react';

export const SmartContextPanel: React.FC<SmartContextProps> = ({ symbol, onAction }) => {
  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <ShieldAlert className="h-4 w-4 text-down" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">风险仪表盘</span>
          <span className="font-mono text-[10px] text-text-secondary">{symbol}</span>
        </div>
      </div>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1.5 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">综合评级</span>
          <span className="rounded bg-quantum-orange/20 px-1.5 py-0.5 font-mono text-[10px] text-quantum-orange">
            B · 中风险
          </span>
        </div>
        <dl className="grid grid-cols-2 gap-x-2 gap-y-1 font-mono text-[10px]">
          <MetricRow label="最大回撤" value="-8.3%" tone="up" />
          <MetricRow label="VaR(95%)" value="-2.1%" tone="up" />
          <MetricRow label="夏普" value="1.42" />
          <MetricRow label="Beta" value="1.15" />
          <MetricRow label="波动率" value="28%" tone="down" />
          <MetricRow label="集中度" value="32%" tone="down" />
        </dl>
      </section>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">风险预警</h3>
        <ul className="flex flex-col gap-0.5 font-mono text-[10px]">
          {[
            { time: '14:32', level: 'warn', msg: '集中度超阈值 32%' },
            { time: '13:15', level: 'warn', msg: '波动率超阈值 28%' },
            { time: '10:08', level: 'info', msg: 'VaR 回归正常' },
          ].map((e) => (
            <li key={e.time} className="flex items-center gap-2">
              <span className="text-text-secondary">{e.time}</span>
              <span
                className={cn(
                  'rounded px-1',
                  e.level === 'error' && 'bg-down/20 text-down',
                  e.level === 'warn' && 'bg-quantum-orange/20 text-quantum-orange',
                  e.level === 'info' && 'bg-quantum-cyan/20 text-quantum-cyan',
                )}
              >
                {e.level.toUpperCase()}
              </span>
              <span className="flex-1 truncate text-text-primary">{e.msg}</span>
            </li>
          ))}
        </ul>
      </section>

      <div className="flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => onAction?.('add-to-kline-overlay', { symbol, risk: true })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-down/50 hover:text-down"
        >
          + 叠K线
        </button>
        <button
          type="button"
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-down/50 hover:text-down"
        >
          设置止损
        </button>
        <button
          type="button"
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-down/50 hover:text-down"
        >
          触发告警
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
