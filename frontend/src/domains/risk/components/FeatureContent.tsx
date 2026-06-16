/**
 * FeatureContent — risk 领域 FeatureContent（骨架接口）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §9.8
 *
 * 内容：风险监控面板
 *   - 风险指标列表（指标/当前值/阈值/状态）
 *   - 风险事件 Feed（时间/级别/来源/消息）
 *   - 批量操作（新建规则/调仓/导出/告警）
 *
 * 状态：骨架接口，待后续 Phase 实现
 */

import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { cn } from '@shared/utils/cn';
import { ShieldAlert } from 'lucide-react';

export const FeatureContent: React.FC<FeatureContentProps> = ({ symbol }) => {
  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <ShieldAlert className="h-4 w-4 text-down" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">风险监控</span>
          <span className="font-mono text-[10px] text-text-secondary">选中：{symbol} · 6 指标</span>
        </div>
      </div>

      {/* 风险指标列表骨架 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1.5 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">风险指标</span>
          <span className="font-mono text-[9px] text-text-secondary">正常 4 / 警告 2</span>
        </div>
        <div className="flex flex-col gap-1">
          {[
            { name: '最大回撤', val: '-8.3%', threshold: '-15%', status: '正常' },
            { name: '夏普比率', val: '1.42', threshold: '>1.0', status: '正常' },
            { name: '集中度', val: '32%', threshold: '<30%', status: '警告' },
            { name: 'VaR(95%)', val: '-2.1%', threshold: '-3%', status: '正常' },
            { name: '波动率', val: '28%', threshold: '<25%', status: '警告' },
            { name: 'Beta', val: '1.15', threshold: '<1.2', status: '正常' },
          ].map((m) => (
            <div
              key={m.name}
              className="flex items-center justify-between rounded bg-deep-space-2/40 px-2 py-1 font-mono text-[10px]"
            >
              <span className="text-text-primary">{m.name}</span>
              <span className="tabular-nums text-text-primary">{m.val}</span>
              <span className="text-text-secondary">阈值 {m.threshold}</span>
              <span
                className={cn(
                  'rounded px-1',
                  m.status === '正常' ? 'bg-up/20 text-up' : 'bg-quantum-orange/20 text-quantum-orange',
                )}
              >
                {m.status}
              </span>
            </div>
          ))}
        </div>
      </section>

      {/* 风险事件 Feed 骨架 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">风险事件</h3>
        <ul className="flex flex-col gap-0.5 font-mono text-[10px]">
          {[
            { time: '14:32', level: 'warn', msg: '集中度超阈值 32% > 30%' },
            { time: '13:15', level: 'warn', msg: '波动率超阈值 28% > 25%' },
            { time: '10:08', level: 'info', msg: 'VaR 回归正常区间' },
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

      {/* 批量操作 */}
      <div className="flex flex-wrap gap-1.5">
        {['+ 新建规则', '一键调仓', '导出风险报告', '触发告警'].map((op) => (
          <button
            key={op}
            type="button"
            className="h-auto rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-down/50 hover:text-down"
          >
            {op}
          </button>
        ))}
      </div>
    </div>
  );
};

export default FeatureContent;
