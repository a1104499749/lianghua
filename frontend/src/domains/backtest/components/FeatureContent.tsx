/**
 * FeatureContent — backtest 领域 FeatureContent（骨架接口）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §9.4
 *
 * 内容：回测与优化面板
 *   - 回测任务列表（策略/区间/收益/最大回撤/夏普）
 *   - 优化器配置（参数空间/目标函数）
 *   - 批量操作（新建/对比/导出/蒙特卡洛）
 *
 * 状态：骨架接口，待后续 Phase 实现
 */

import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { cn } from '@shared/utils/cn';
import { History } from 'lucide-react';

export const FeatureContent: React.FC<FeatureContentProps> = ({ symbol }) => {
  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <History className="h-4 w-4 text-quantum-blue" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">回测与优化</span>
          <span className="font-mono text-[10px] text-text-secondary">当前股票：{symbol} · 24 任务</span>
        </div>
      </div>

      {/* 回测任务列表骨架 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1.5 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">回测任务</span>
          <span className="font-mono text-[9px] text-text-secondary">最近 7 天</span>
        </div>
        <div className="flex flex-col gap-1">
          {[
            { name: '双均线金叉', range: '2023-01 ~ 2024-06', ret: 0.32, dd: -0.08, sharpe: 1.42 },
            { name: 'RSI 反弹', range: '2023-06 ~ 2024-06', ret: 0.18, dd: -0.12, sharpe: 0.95 },
            { name: '突破前高', range: '2022-01 ~ 2024-06', ret: -0.05, dd: -0.21, sharpe: -0.32 },
          ].map((t) => (
            <div
              key={t.name}
              className="flex flex-col gap-0.5 rounded bg-deep-space-2/40 px-2 py-1 font-mono text-[10px]"
            >
              <div className="flex items-center justify-between">
                <span className="text-text-primary">{t.name}</span>
                <span className={cn(t.ret >= 0 ? 'color-up' : 'color-down')}>{(t.ret * 100).toFixed(1)}%</span>
              </div>
              <div className="flex items-center justify-between text-[9px] text-text-secondary">
                <span>{t.range}</span>
                <span>DD {t.dd.toFixed(2)}</span>
                <span>Sharpe {t.sharpe.toFixed(2)}</span>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* 优化器配置骨架 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">优化器</h3>
        <div className="flex flex-wrap gap-1.5 font-mono text-[10px]">
          {['网格搜索', '目标：夏普', '迭代 1000'].map((cfg) => (
            <span
              key={cfg}
              className="rounded border border-border bg-deep-space-2/40 px-1.5 py-0.5 text-text-secondary"
            >
              {cfg}
            </span>
          ))}
        </div>
      </section>

      {/* 批量操作 */}
      <div className="flex flex-wrap gap-1.5">
        {['+ 新建回测', '结果对比', '导出报告', '蒙特卡洛'].map((op) => (
          <button
            key={op}
            type="button"
            className="h-auto rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-blue/50 hover:text-quantum-blue"
          >
            {op}
          </button>
        ))}
      </div>
    </div>
  );
};

export default FeatureContent;
