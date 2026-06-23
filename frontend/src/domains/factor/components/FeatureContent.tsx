/**
 * FeatureContent — factor 领域 FeatureContent
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §9.2
 *
 * 内容：因子筛选与分析面板
 *   - 因子筛选器（分类/状态/排序）
 *   - 因子列表（IC/IR/胜率/状态/操作）
 *   - 批量操作（新建/回测/导出/相关性矩阵）
 *
 * 数据层：useFactorList（Query）+ useNameFactor（Mutation，Phase 7 LLM 命名）
 */

import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { Button } from '@shared/components/ui';
import { cn } from '@shared/utils/cn';
import { FlaskConical, Loader2, RefreshCw, Sparkles } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useFactorList, useNameFactor } from '../hooks';
import { FactorSkeleton } from './FactorSkeleton';

export const FeatureContent: React.FC<FeatureContentProps> = ({ symbol }) => {
  const [activeCategory, setActiveCategory] = useState<string>('全部');
  const [selectedFactor, setSelectedFactor] = useState<string | null>(null);

  const { data: factorList, isLoading, error, refetch } = useFactorList();
  const nameFactorMutation = useNameFactor();

  // 分类聚合
  const categories = useMemo(() => {
    if (!factorList?.factors) return ['全部'];
    const cats = new Set<string>();
    factorList.factors.forEach((f) => {
      cats.add(f.category || '其他');
    });
    return ['全部', ...Array.from(cats).sort()];
  }, [factorList]);

  // 按分类过滤
  const filteredFactors = useMemo(() => {
    if (!factorList?.factors) return [];
    if (activeCategory === '全部') return factorList.factors;
    return factorList.factors.filter((f) => (f.category || '其他') === activeCategory);
  }, [factorList, activeCategory]);

  const handleNameFactor = (factorName: string) => {
    setSelectedFactor(factorName);
    nameFactorMutation.mutate({ factor: factorName });
  };

  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <FlaskConical className="h-4 w-4 text-quantum-purple" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">因子筛选与分析</span>
          <span className="font-mono text-[10px] text-text-secondary">
            当前股票：{symbol} · {factorList?.count ?? 0} 因子库
          </span>
        </div>
      </div>

      {/* 因子筛选器 */}
      {!isLoading && !error && (
        <section className="rounded-md border border-border bg-deep-space/40 p-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[10px] text-text-secondary">分类：</span>
            {categories.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setActiveCategory(cat)}
                className={cn(
                  'h-auto rounded px-1.5 py-0.5 text-[10px] transition-colors',
                  cat === activeCategory
                    ? 'bg-quantum-purple/20 text-quantum-purple'
                    : 'text-text-secondary hover:bg-white/5',
                )}
              >
                {cat}
              </button>
            ))}
          </div>
        </section>
      )}

      {/* 因子列表 / 骨架屏 / 错误状态 */}
      {isLoading ? (
        <FactorSkeleton />
      ) : error ? (
        <div className="flex flex-col items-center justify-center gap-3 rounded-md border border-border bg-deep-space/40 py-6">
          <div className="flex items-center gap-2 text-down">
            <span className="text-[11px]">
              加载失败：{error instanceof Error ? error.message : '未知错误'}
            </span>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={() => refetch()}
            className="h-7 gap-1 px-3 text-[10px]"
          >
            <RefreshCw className="h-3 w-3" />
            重试
          </Button>
        </div>
      ) : (
        <section className="rounded-md border border-border bg-deep-space/40 p-2">
          <div className="mb-1.5 flex items-center justify-between border-b border-border pb-1">
            <span className="font-display text-[10px] font-semibold text-text-secondary">因子列表</span>
            <span className="font-mono text-[9px] text-text-secondary">共 {filteredFactors.length} 个</span>
          </div>

          {filteredFactors.length === 0 ? (
            <div className="py-4 text-center text-[10px] text-text-secondary">暂无因子</div>
          ) : (
            <div className="flex max-h-48 flex-col gap-1 overflow-y-auto">
              {filteredFactors.map((factor) => {
                const isSelected = selectedFactor === factor.name;
                const namingResult = nameFactorMutation.data;
                const displayName =
                  isSelected && namingResult?.factor === factor.name && namingResult.source === 'llm'
                    ? namingResult.name
                    : factor.name;
                return (
                  <div
                    key={factor.name}
                    className="flex items-center justify-between rounded bg-deep-space-2/40 px-2 py-1 font-mono text-[10px]"
                  >
                    <span className="text-text-primary">{displayName}</span>
                    <span className="rounded bg-white/5 px-1 text-[9px] text-text-secondary">
                      {factor.category || '-'}
                    </span>
                    <button
                      type="button"
                      onClick={() => handleNameFactor(factor.name)}
                      disabled={isSelected && nameFactorMutation.isPending}
                      className="flex items-center gap-0.5 rounded border border-border px-1.5 py-0.5 text-[9px] text-text-secondary transition-colors hover:border-quantum-purple/50 hover:text-quantum-purple disabled:opacity-50"
                      title="LLM 智能命名（Phase 7）"
                    >
                      {isSelected && nameFactorMutation.isPending ? (
                        <Loader2 className="h-2 w-2 animate-spin" />
                      ) : (
                        <Sparkles className="h-2 w-2" />
                      )}
                      命名
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      )}

      {/* LLM 命名状态提示 */}
      {nameFactorMutation.data && (
        <div
          className={cn(
            'rounded border px-2 py-1 text-[9px]',
            nameFactorMutation.data.source === 'llm'
              ? 'border-quantum-purple/40 bg-quantum-purple/10 text-quantum-purple'
              : 'border-border bg-deep-space/40 text-text-secondary',
          )}
        >
          {nameFactorMutation.data.source === 'llm'
            ? `✨ LLM 命名：${nameFactorMutation.data.factor} → ${nameFactorMutation.data.name}`
            : `⚠️ LLM 不可用，回退到原名：${nameFactorMutation.data.factor}`}
        </div>
      )}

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
