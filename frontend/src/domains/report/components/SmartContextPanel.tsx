/**
 * SmartContextPanel — report 领域 Smart Context（骨架接口）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §8.7
 *
 * 内容：Report Library
 *   - 最近报告头部（名称/类型/生成时间）
 *   - 关键指标（总数/今日/订阅/异常）
 *   - 最近生成 TOP3
 *   - 操作按钮
 *
 * 关键操作：查看报告 / 订阅邮件 / 导出 PDF
 */

import type { SmartContextProps } from '@shared/config/smartContextRegistry';
import { FileText } from 'lucide-react';

export const SmartContextPanel: React.FC<SmartContextProps> = ({ symbol, onAction }) => {
  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <FileText className="h-4 w-4 text-quantum-pink" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">报告库</span>
          <span className="font-mono text-[10px] text-text-secondary">{symbol}</span>
        </div>
      </div>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">关键指标</h3>
        <dl className="grid grid-cols-2 gap-x-2 gap-y-1 font-mono text-[10px]">
          <MetricRow label="报告总数" value="36" />
          <MetricRow label="今日生成" value="3" />
          <MetricRow label="订阅中" value="5" />
          <MetricRow label="生成失败" value="0" />
        </dl>
      </section>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">最近生成</h3>
        <ul className="flex flex-col gap-0.5 font-mono text-[10px]">
          {[
            { name: '2024-06-16 日报', time: '18:00', type: '日报' },
            { name: '2024-W24 周报', time: '20:00', type: '周报' },
            { name: '双均线策略回顾', time: '14:30', type: '策略' },
          ].map((r) => (
            <li key={r.name} className="flex items-center justify-between">
              <span className="truncate text-text-primary">{r.name}</span>
              <span className="rounded bg-white/10 px-1 text-text-secondary">{r.type}</span>
              <span className="text-text-secondary">{r.time}</span>
            </li>
          ))}
        </ul>
      </section>

      <div className="flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => onAction?.('navigate-to-domain', { domain: 'report', symbol })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-pink/50 hover:text-quantum-pink"
        >
          查看报告
        </button>
        <button
          type="button"
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-pink/50 hover:text-quantum-pink"
        >
          订阅邮件
        </button>
        <button
          type="button"
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-pink/50 hover:text-quantum-pink"
        >
          导出 PDF
        </button>
      </div>
    </div>
  );
};

interface MetricRowProps {
  label: string;
  value: string;
}

const MetricRow: React.FC<MetricRowProps> = ({ label, value }) => (
  <div className="flex items-center justify-between">
    <dt className="text-text-secondary">{label}</dt>
    <dd className="tabular-nums text-text-primary">{value}</dd>
  </div>
);

export default SmartContextPanel;
