/**
 * FeatureContent — monitor 领域 FeatureContent（骨架接口）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §9.6
 *
 * 内容：告警与监控面板
 *   - 告警规则列表（名称/触发条件/状态/最近触发）
 *   - 实时告警 Feed（时间/级别/来源/消息）
 *   - 批量操作（新建规则/订阅/导出/静默）
 *
 * 状态：骨架接口，待后续 Phase 实现
 */

import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { cn } from '@shared/utils/cn';
import { Bell } from 'lucide-react';

export const FeatureContent: React.FC<FeatureContentProps> = ({ symbol }) => {
  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <Bell className="h-4 w-4 text-quantum-orange" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">告警与监控</span>
          <span className="font-mono text-[10px] text-text-secondary">选中：{symbol} · 18 规则</span>
        </div>
      </div>

      {/* 告警规则骨架 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1.5 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">告警规则</span>
          <span className="font-mono text-[9px] text-text-secondary">启用 12 / 暂停 6</span>
        </div>
        <div className="flex flex-col gap-1">
          {[
            { name: '价格突破 18.00', status: '启用', last: '2h前' },
            { name: 'RSI > 70 超买', status: '启用', last: '未触发' },
            { name: '成交量放大 2x', status: '启用', last: '1d前' },
            { name: '跌停预警', status: '暂停', last: '3d前' },
          ].map((r) => (
            <div
              key={r.name}
              className="flex items-center justify-between rounded bg-deep-space-2/40 px-2 py-1 font-mono text-[10px]"
            >
              <span className="text-text-primary">{r.name}</span>
              <span
                className={cn(
                  r.status === '启用'
                    ? 'rounded bg-quantum-orange/20 px-1 text-quantum-orange'
                    : 'rounded bg-white/10 px-1 text-text-secondary',
                )}
              >
                {r.status}
              </span>
              <span className="text-text-secondary">{r.last}</span>
            </div>
          ))}
        </div>
      </section>

      {/* 实时告警 Feed 骨架 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">实时告警 Feed</h3>
        <ul className="flex flex-col gap-0.5 font-mono text-[10px]">
          {[
            { time: '14:32:15', level: 'warn', msg: '600519 价格突破 1750' },
            { time: '14:28:03', level: 'info', msg: '000858 RSI 进入超卖区' },
            { time: '14:15:42', level: 'error', msg: '002594 成交量异常放大' },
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

      {/* 批量操作 */}
      <div className="flex flex-wrap gap-1.5">
        {['+ 新建规则', '订阅告警', '导出日志', '一键静默'].map((op) => (
          <button
            key={op}
            type="button"
            className="h-auto rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-orange/50 hover:text-quantum-orange"
          >
            {op}
          </button>
        ))}
      </div>
    </div>
  );
};

export default FeatureContent;
