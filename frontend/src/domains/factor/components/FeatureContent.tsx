/**
 * FeatureContent — factor 领域 FeatureContent（骨架接口）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §9.2
 *
 * 内容：因子筛选与分析面板
 *   - 因子筛选器（分类/状态/排序）
 *   - 因子列表（IC/IR/胜率/状态/操作）
 *   - 批量操作（新建/回测/导出/相关性矩阵）
 *
 * 状态：骨架接口，待后续 Phase 实现
 */

import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { cn } from '@shared/utils/cn';
import { FlaskConical } from 'lucide-react';

export const FeatureContent: React.FC<FeatureContentProps> = ({ symbol }) => {
  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <FlaskConical className="h-4 w-4 text-quantum-purple" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">因子筛选与分析</span>
          <span className="font-mono text-[10px] text-text-secondary">当前股票：{symbol} · 29 因子库</span>
        </div>
      </div>

      {/* 因子筛选器骨架 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[10px] text-text-secondary">分类：</span>
          {['全部', '价格动量(8)', 'K线形态(5)', '成交量(5)'].map((cat, i) => (
            <button
              key={cat}
              type="button"
              className={cn(
                'h-auto rounded px-1.5 py-0.5 text-[10px] transition-colors',
                i === 0 ? 'bg-quantum-purple/20 text-quantum-purple' : 'text-text-secondary hover:bg-white/5',
              )}
            >
              {cat}
            </button>
          ))}
        </div>
      </section>

      {/* 因子列表骨架 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1.5 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">因子列表</span>
          <span className="font-mono text-[9px] text-text-secondary">共 29 个</span>
        </div>
        <div className="flex flex-col gap-1">
          {['动量_20日', '波动率_反转', '成交量_OBV', '均线_多头排列', 'RSI_超卖'].map((name, i) => (
            <div
              key={name}
              className="flex items-center justify-between rounded bg-deep-space-2/40 px-2 py-1 font-mono text-[10px]"
            >
              <span className="text-text-primary">{name}</span>
              <span className="text-text-secondary">
                IC={((i + 1) * 0.01).toFixed(3)} IR={((i + 1) * 0.1).toFixed(2)}
              </span>
              <span className={cn(i % 2 === 0 ? 'color-up' : 'color-down')}>{60 + i * 3}% 胜率</span>
              <button
                type="button"
                className="rounded border border-border px-1.5 py-0.5 text-[9px] text-text-secondary hover:text-text-primary"
              >
                叠K线
              </button>
            </div>
          ))}
        </div>
      </section>

      {/* 批量操作 */}
      <div className="flex flex-wrap gap-1.5">
        {['+ 新建因子', '批量回测', '导出因子组合', '因子相关性矩阵'].map((op) => (
          <button
            key={op}
            type="button"
            className="h-auto rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-purple/50 hover:text-quantum-purple"
          >
            {op}
          </button>
        ))}
      </div>
    </div>
  );
};

export default FeatureContent;
