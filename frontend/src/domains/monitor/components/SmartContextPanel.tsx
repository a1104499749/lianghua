/**
 * SmartContextPanel — monitor 领域 Smart Context（骨架接口）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §8.6
 *
 * 内容：Alert Dashboard
 *   - 当前股票告警头部（启用规则数/今日触发数）
 *   - 关键指标（启用/触发/静默/异常）
 *   - 今日触发 TOP3
 *   - 操作按钮
 *
 * 关键操作：添加到K线叠加 / 新建规则 / 一键静默
 */

import type { SmartContextProps } from '@shared/config/smartContextRegistry';
import { cn } from '@shared/utils/cn';
import { Bell } from 'lucide-react';

export const SmartContextPanel: React.FC<SmartContextProps> = ({ symbol, onAction }) => {
  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <Bell className="h-4 w-4 text-quantum-orange" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">告警仪表盘</span>
          <span className="font-mono text-[10px] text-text-secondary">{symbol}</span>
        </div>
      </div>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">关键指标</h3>
        <dl className="grid grid-cols-2 gap-x-2 gap-y-1 font-mono text-[10px]">
          <MetricRow label="启用规则" value="12" />
          <MetricRow label="今日触发" value="8" tone="up" />
          <MetricRow label="静默中" value="2" />
          <MetricRow label="异常" value="1" tone="down" />
        </dl>
      </section>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">今日触发 TOP3</h3>
        <ul className="flex flex-col gap-0.5 font-mono text-[10px]">
          {[
            { time: '14:32', level: 'warn', msg: '价格突破 1750' },
            { time: '11:20', level: 'info', msg: 'RSI 进入超卖' },
            { time: '09:45', level: 'error', msg: '成交量异常' },
          ].map((a) => (
            <li key={a.time} className="flex items-center gap-2">
              <span className="text-text-secondary">{a.time}</span>
              <span
                className={cn(
                  'rounded px-1',
                  a.level === 'error' && 'bg-down/20 text-down',
                  a.level === 'warn' && 'bg-quantum-orange/20 text-quantum-orange',
                  a.level === 'info' && 'bg-quantum-cyan/20 text-quantum-cyan',
                )}
              >
                {a.level.toUpperCase()}
              </span>
              <span className="flex-1 truncate text-text-primary">{a.msg}</span>
            </li>
          ))}
        </ul>
      </section>

      <div className="flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => onAction?.('add-to-kline-overlay', { symbol, alert: true })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-orange/50 hover:text-quantum-orange"
        >
          + 叠K线
        </button>
        <button
          type="button"
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-orange/50 hover:text-quantum-orange"
        >
          新建规则
        </button>
        <button
          type="button"
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-orange/50 hover:text-quantum-orange"
        >
          一键静默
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
