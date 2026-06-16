/**
 * FeatureContent — report 领域 FeatureContent（骨架接口）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §9.7
 *
 * 内容：报告库与生成面板
 *   - 报告列表（名称/类型/区间/生成时间）
 *   - 报告模板（日报/周报/月报/自定义）
 *   - 批量操作（新建/导出/订阅/对比）
 *
 * 状态：骨架接口，待后续 Phase 实现
 */

import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { FileText } from 'lucide-react';

export const FeatureContent: React.FC<FeatureContentProps> = ({ symbol }) => {
  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <FileText className="h-4 w-4 text-quantum-pink" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">报告库</span>
          <span className="font-mono text-[10px] text-text-secondary">选中：{symbol} · 36 报告</span>
        </div>
      </div>

      {/* 报告模板骨架 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">报告模板</h3>
        <div className="flex flex-wrap gap-1.5 font-mono text-[10px]">
          {['日报', '周报', '月报', '策略回顾', '风险报告', '自定义'].map((tpl, i) => (
            <button
              key={tpl}
              type="button"
              className={
                i === 0
                  ? 'rounded bg-quantum-pink/20 px-1.5 py-0.5 text-quantum-pink'
                  : 'rounded border border-border px-1.5 py-0.5 text-text-secondary hover:text-quantum-pink'
              }
            >
              {tpl}
            </button>
          ))}
        </div>
      </section>

      {/* 报告列表骨架 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1.5 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">报告列表</span>
          <span className="font-mono text-[9px] text-text-secondary">最近 30 天</span>
        </div>
        <div className="flex flex-col gap-1">
          {[
            { name: '2024-06-16 日报', type: '日报', time: '06-16 18:00' },
            { name: '2024-W24 周报', type: '周报', time: '06-16 20:00' },
            { name: '双均线策略回顾', type: '策略', time: '06-15 14:30' },
            { name: '组合风险月报', type: '风险', time: '06-01 09:00' },
          ].map((r) => (
            <div
              key={r.name}
              className="flex items-center justify-between rounded bg-deep-space-2/40 px-2 py-1 font-mono text-[10px]"
            >
              <span className="text-text-primary">{r.name}</span>
              <span className="rounded bg-white/10 px-1 text-text-secondary">{r.type}</span>
              <span className="text-text-secondary">{r.time}</span>
            </div>
          ))}
        </div>
      </section>

      {/* 批量操作 */}
      <div className="flex flex-wrap gap-1.5">
        {['+ 新建报告', '导出 PDF', '订阅邮件', '版本对比'].map((op) => (
          <button
            key={op}
            type="button"
            className="h-auto rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-pink/50 hover:text-quantum-pink"
          >
            {op}
          </button>
        ))}
      </div>
    </div>
  );
};

export default FeatureContent;
