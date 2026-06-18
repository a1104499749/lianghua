/**
 * SmartContextPanel — factor 领域 Smart Context（接入真实 API）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §8.2
 *
 * 数据源：useFactorList（GET /factor/list）
 *
 * 内容：Factor Analysis Panel
 *   - TOP 因子（按名称排序前 3 个）
 *   - 因子分布统计（按 category 分组计数）
 *   - 因子总数
 *
 * 关键操作：添加到K线叠加 / 编辑因子 / 批量回测
 */

import type { SmartContextProps } from '@shared/config/smartContextRegistry';
import { FlaskConical, Loader2 } from 'lucide-react';
import { useMemo } from 'react';
import { useFactorList } from '../hooks';
import type { FactorSpec } from '../types';

export const SmartContextPanel: React.FC<SmartContextProps> = ({ symbol, onAction }) => {
  const { data, isLoading, error } = useFactorList();

  const factors: FactorSpec[] = useMemo(() => data?.factors ?? [], [data]);

  // TOP 因子：按名称排序取前 3
  const topFactors = useMemo(
    () => [...factors].sort((a, b) => a.name.localeCompare(b.name)).slice(0, 3),
    [factors],
  );

  // 因子分布：按 category 分组计数
  const categoryStats = useMemo(() => {
    const map = new Map<string, number>();
    for (const f of factors) {
      map.set(f.category, (map.get(f.category) ?? 0) + 1);
    }
    return Array.from(map.entries()).sort((a, b) => b[1] - a[1]);
  }, [factors]);

  const totalCount = data?.count ?? factors.length;

  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <FlaskConical className="h-4 w-4 text-quantum-purple" />
        <div className="flex flex-1 flex-col">
          <span className="font-display text-xs font-semibold">因子分析</span>
          <span className="font-mono text-[10px] text-text-secondary">{symbol}</span>
        </div>
        <span className="font-mono text-[10px] text-text-secondary">共 {totalCount} 个</span>
      </div>

      {/* TOP 因子 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">TOP 因子</span>
          {isLoading && <Loader2 className="h-3 w-3 animate-spin text-text-secondary" />}
        </div>
        {error ? (
          <div className="py-2 text-center text-[10px] text-down">
            加载失败：{error instanceof Error ? error.message : '未知错误'}
          </div>
        ) : topFactors.length > 0 ? (
          <ul className="flex flex-col gap-0.5 font-mono text-[10px]">
            {topFactors.map((f) => (
              <li key={f.name} className="flex items-center justify-between">
                <span className="text-text-primary">{f.name}</span>
                <span className="rounded bg-quantum-purple/10 px-1 text-[9px] text-quantum-purple">
                  {f.category}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <div className="py-2 text-center text-[10px] text-text-secondary">暂无数据</div>
        )}
      </section>

      {/* 因子分布统计 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">因子分布</span>
        </div>
        {error ? (
          <div className="py-2 text-center text-[10px] text-down">加载失败</div>
        ) : categoryStats.length > 0 ? (
          <ul className="flex flex-col gap-0.5 font-mono text-[10px]">
            {categoryStats.map(([category, count]) => (
              <li key={category} className="flex items-center justify-between">
                <span className="text-text-secondary">{category}</span>
                <span className="tabular-nums text-text-primary">{count}</span>
              </li>
            ))}
          </ul>
        ) : (
          <div className="py-2 text-center text-[10px] text-text-secondary">暂无数据</div>
        )}
      </section>

      <div className="flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => onAction?.('add-to-kline-overlay', { symbol, factorId: topFactors[0]?.name })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-purple/50 hover:text-quantum-purple"
        >
          + 叠加K线
        </button>
        <button
          type="button"
          onClick={() => onAction?.('edit-factor')}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-purple/50 hover:text-quantum-purple"
        >
          编辑因子
        </button>
        <button
          type="button"
          onClick={() => onAction?.('batch-backtest', { symbol })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-purple/50 hover:text-quantum-purple"
        >
          批量回测
        </button>
      </div>
    </div>
  );
};

export default SmartContextPanel;
