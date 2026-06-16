/**
 * FeatureContent — strategy 领域 FeatureContent（骨架接口）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §9.3
 *
 * 内容：策略编辑与信号生成面板
 *   - 策略列表（名称/状态/胜率/最近信号）
 *   - 信号生成器（条件/参数/预览）
 *   - 批量操作（新建/回测/导出/订阅）
 *
 * 状态：骨架接口，待后续 Phase 实现
 */

import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { cn } from '@shared/utils/cn';
import { Workflow } from 'lucide-react';

export const FeatureContent: React.FC<FeatureContentProps> = ({ symbol }) => {
  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <Workflow className="h-4 w-4 text-quantum-cyan" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">策略编辑与信号</span>
          <span className="font-mono text-[10px] text-text-secondary">当前股票：{symbol} · 12 策略</span>
        </div>
      </div>

      {/* 策略列表骨架 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1.5 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">策略列表</span>
          <span className="font-mono text-[9px] text-text-secondary">运行中 8 / 暂停 4</span>
        </div>
        <div className="flex flex-col gap-1">
          {[
            { name: '双均线金叉', status: '运行', win: 0.62, signal: '买入 2h前' },
            { name: 'RSI 超卖反弹', status: '运行', win: 0.55, signal: '观望' },
            { name: '突破前高', status: '暂停', win: 0.48, signal: '卖出 1d前' },
            { name: '量价齐升', status: '运行', win: 0.71, signal: '买入 30m前' },
          ].map((s) => (
            <div
              key={s.name}
              className="flex items-center justify-between rounded bg-deep-space-2/40 px-2 py-1 font-mono text-[10px]"
            >
              <span className="text-text-primary">{s.name}</span>
              <span
                className={cn(
                  s.status === '运行'
                    ? 'rounded bg-quantum-cyan/20 px-1 text-quantum-cyan'
                    : 'rounded bg-white/10 px-1 text-text-secondary',
                )}
              >
                {s.status}
              </span>
              <span className={cn(s.win >= 0.5 ? 'color-up' : 'color-down')}>{(s.win * 100).toFixed(0)}%</span>
              <span className="text-text-secondary">{s.signal}</span>
            </div>
          ))}
        </div>
      </section>

      {/* 信号生成器骨架 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">信号生成器</h3>
        <div className="flex flex-wrap gap-1.5 font-mono text-[10px]">
          {['MA(5,20)', 'RSI(14,30,70)', 'MACD(12,26,9)'].map((cond) => (
            <span
              key={cond}
              className="rounded border border-border bg-deep-space-2/40 px-1.5 py-0.5 text-text-secondary"
            >
              {cond}
            </span>
          ))}
          <button
            type="button"
            className="rounded border border-dashed border-border px-1.5 py-0.5 text-text-secondary hover:text-quantum-cyan"
          >
            + 条件
          </button>
        </div>
      </section>

      {/* 批量操作 */}
      <div className="flex flex-wrap gap-1.5">
        {['+ 新建策略', '批量回测', '导出信号', '订阅告警'].map((op) => (
          <button
            key={op}
            type="button"
            className="h-auto rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-cyan/50 hover:text-quantum-cyan"
          >
            {op}
          </button>
        ))}
      </div>
    </div>
  );
};

export default FeatureContent;
