/**
 * FeatureContent — portfolio 领域 FeatureContent（骨架接口）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §9.5
 *
 * 内容：持仓与资金面板
 *   - 持仓列表（代码/数量/成本/市值/盈亏）
 *   - 资金账户（可用/冻结/总资产）
 *   - 批量操作（模拟下单/调仓/导出）
 *
 * 状态：骨架接口，待后续 Phase 实现
 */

import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { cn } from '@shared/utils/cn';
import { Wallet } from 'lucide-react';

export const FeatureContent: React.FC<FeatureContentProps> = ({ symbol }) => {
  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <Wallet className="h-4 w-4 text-quantum-green" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">持仓与资金</span>
          <span className="font-mono text-[10px] text-text-secondary">选中：{symbol} · 5 持仓</span>
        </div>
      </div>

      {/* 资金账户骨架 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="grid grid-cols-3 gap-2 font-mono text-[10px]">
          <div className="flex flex-col">
            <span className="text-[9px] text-text-secondary">可用</span>
            <span className="tabular-nums text-text-primary">¥128,450</span>
          </div>
          <div className="flex flex-col">
            <span className="text-[9px] text-text-secondary">冻结</span>
            <span className="tabular-nums text-text-primary">¥5,000</span>
          </div>
          <div className="flex flex-col">
            <span className="text-[9px] text-text-secondary">总资产</span>
            <span className="tabular-nums color-up">¥452,300</span>
          </div>
        </div>
      </section>

      {/* 持仓列表骨架 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1.5 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">持仓列表</span>
          <span className="font-mono text-[9px] text-text-secondary">总盈亏 +12.3%</span>
        </div>
        <div className="flex flex-col gap-1">
          {[
            { code: '600519', name: '贵州茅台', qty: 100, cost: 1680, cur: 1750, pnl: 0.042 },
            { code: '000858', name: '五粮液', qty: 500, cost: 165, cur: 158, pnl: -0.042 },
            { code: '002594', name: '比亚迪', qty: 200, cost: 245, cur: 268, pnl: 0.094 },
          ].map((p) => (
            <div
              key={p.code}
              className="flex items-center justify-between rounded bg-deep-space-2/40 px-2 py-1 font-mono text-[10px]"
            >
              <span className="text-text-primary">
                {p.code} {p.name}
              </span>
              <span className="text-text-secondary">{p.qty}股</span>
              <span className="text-text-secondary">@{p.cost.toFixed(2)}</span>
              <span className={cn(p.pnl >= 0 ? 'color-up' : 'color-down')}>{(p.pnl * 100).toFixed(1)}%</span>
            </div>
          ))}
        </div>
      </section>

      {/* 批量操作 */}
      <div className="flex flex-wrap gap-1.5">
        {['+ 模拟下单', '一键调仓', '导出持仓', '资金流水'].map((op) => (
          <button
            key={op}
            type="button"
            className="h-auto rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-green/50 hover:text-quantum-green"
          >
            {op}
          </button>
        ))}
      </div>
    </div>
  );
};

export default FeatureContent;
