/**
 * FeatureContent — strategy 领域 FeatureContent
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §9.3
 *
 * 内容：策略编辑与信号生成面板
 *   - 策略列表（名称/参数/操作）
 *   - 信号生成器（选择策略 → 生成信号 → 显示信号统计）
 *   - 信号规则列表（useSignalRules）
 *   - 双击策略行叠加/取消叠加到 K 线
 *
 * 数据层：useStrategyList + useGenerateSignals + useSignalRules + useSignalStats
 */

import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { cn } from '@shared/utils/cn';
import { Eye, Layers, Loader2, MousePointer2, Play, Workflow } from 'lucide-react';
import { useMemo, useState } from 'react';
import {
  useGenerateSignals,
  useSignalRules,
  useSignalStats,
  useStrategyList,
} from '../hooks';
import { useStrategyStore } from '../store/useStrategyStore';

export interface StrategyFeatureContentProps extends FeatureContentProps {
  /** K 线 overlay 变化回调（可选，由容器层传入以直接驱动 MarkerProvider） */
  onOverlayChange?: (name: string, signals: Record<string, number> | null) => void;
}

export const FeatureContent: React.FC<StrategyFeatureContentProps> = ({ symbol, onOverlayChange }) => {
  const [signalResult, setSignalResult] = useState<Record<string, number> | null>(null);

  // 业务状态（存储在策略领域 store，不放入 useGlobalStore）
  const selectedStrategy = useStrategyStore((s) => s.selectedStrategy);
  const setSelectedStrategy = useStrategyStore((s) => s.setSelectedStrategy);
  const toggleOverlayStrategy = useStrategyStore((s) => s.toggleOverlayStrategy);
  const isStrategyOverlaid = useStrategyStore((s) => s.isStrategyOverlaid);
  const overlaidStrategies = useStrategyStore((s) => s.overlaidStrategies);

  // 数据层
  const { data: strategyList, isLoading: strategiesLoading, error: strategiesError } = useStrategyList();
  const { data: rulesData } = useSignalRules();
  const { data: statsData } = useSignalStats();
  const generateSignalsMutation = useGenerateSignals();

  const klineType = useStrategyStore((s) => s.klineType);

  // 策略列表
  const strategies = useMemo(() => strategyList?.strategies ?? [], [strategyList]);

  // 信号统计
  const stats = useMemo(() => {
    if (!statsData || typeof statsData !== 'object') return null;
    const s = statsData as Record<string, unknown>;
    return {
      total: (s.total as number) ?? 0,
      buy: (s.buy as number) ?? 0,
      sell: (s.sell as number) ?? 0,
    };
  }, [statsData]);

  // 信号规则
  const rules = useMemo(() => {
    if (!rulesData || typeof rulesData !== 'object') return [];
    const d = rulesData as { rules?: unknown[] };
    return Array.isArray(d.rules) ? d.rules : [];
  }, [rulesData]);

  // 通知 K 线层 overlay 信号变化
  const notifyOverlayChange = (name: string, signals: Record<string, number> | null) => {
    onOverlayChange?.(name, signals);
  };

  // 生成信号
  const handleGenerateSignals = (strategyName: string) => {
    if (!symbol) return;
    setSelectedStrategy(strategyName);
    setSignalResult(null);
    generateSignalsMutation.mutate(
      { code: symbol, strategy: strategyName, kline_type: klineType },
      {
        onSuccess: (data) => {
          const signals = data.signals ?? {};
          setSignalResult(signals);
          // 若该策略已叠加到 K 线，同步刷新 markers
          if (isStrategyOverlaid(strategyName)) {
            notifyOverlayChange(strategyName, signals);
          }
        },
      },
    );
  };

  // 单击选中 / 双击叠加
  const handleSelect = (name: string) => {
    setSelectedStrategy(name);
  };

  const handleDoubleClick = (name: string) => {
    const willOverlay = !isStrategyOverlaid(name);
    toggleOverlayStrategy(name);

    if (willOverlay) {
      // 若当前已缓存该策略信号则直接同步，否则等生成后通过 onSuccess 回调同步
      const signals = selectedStrategy === name ? signalResult : null;
      notifyOverlayChange(name, signals);
    } else {
      notifyOverlayChange(name, null);
    }
  };

  // 信号统计（买入/卖出/观望）
  const signalStats = useMemo(() => {
    if (!signalResult) return null;
    const values = Object.values(signalResult);
    return {
      buy: values.filter((v) => v === 1).length,
      sell: values.filter((v) => v === -1).length,
      hold: values.filter((v) => v === 0).length,
      total: values.length,
    };
  }, [signalResult]);

  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <Workflow className="h-4 w-4 text-quantum-cyan" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">策略编辑与信号</span>
          <span className="font-mono text-[10px] text-text-secondary">
            当前股票：{symbol} · {strategies.length} 策略
          </span>
        </div>
      </div>

      {/* 信号统计概览 */}
      {stats && (
        <section className="rounded-md border border-border bg-deep-space/40 p-2">
          <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
            <span className="font-display text-[10px] font-semibold text-text-secondary">信号统计</span>
            <span className="font-mono text-[9px] text-text-secondary">总计 {stats.total}</span>
          </div>
          <div className="grid grid-cols-3 gap-1.5 font-mono text-[10px]">
            <div className="rounded bg-up/10 px-1.5 py-1 text-center text-up">
              买入 {stats.buy}
            </div>
            <div className="rounded bg-down/10 px-1.5 py-1 text-center text-down">
              卖出 {stats.sell}
            </div>
            <div className="rounded bg-white/5 px-1.5 py-1 text-center text-text-secondary">
              观望 {Math.max(0, stats.total - stats.buy - stats.sell)}
            </div>
          </div>
        </section>
      )}

      {/* 策略列表 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1.5 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">策略列表</span>
          <span className="font-mono text-[9px] text-text-secondary">{strategies.length} 个</span>
        </div>

        {strategiesLoading ? (
          <div className="flex items-center justify-center py-4 text-text-secondary">
            <Loader2 className="mr-1.5 h-3 w-3 animate-spin" />
            <span className="text-[10px]">加载策略列表...</span>
          </div>
        ) : strategiesError ? (
          <div className="py-4 text-center text-[10px] text-down">
            加载失败：{strategiesError instanceof Error ? strategiesError.message : '未知错误'}
          </div>
        ) : strategies.length === 0 ? (
          <div className="py-4 text-center text-[10px] text-text-secondary">暂无策略</div>
        ) : (
          <div className="flex max-h-48 flex-col gap-1 overflow-y-auto">
            {strategies.map((s) => {
              const isSelected = selectedStrategy === s.name;
              const isGenerating = isSelected && generateSignalsMutation.isPending;
              const isOverlaid = isStrategyOverlaid(s.name);
              return (
                <div
                  key={s.name}
                  role="button"
                  tabIndex={0}
                  onClick={() => handleSelect(s.name)}
                  onDoubleClick={() => handleDoubleClick(s.name)}
                  className={cn(
                    'group flex cursor-pointer items-center justify-between rounded border border-transparent px-2 py-1.5 font-mono text-[10px] transition-colors',
                    'bg-deep-space-2/40 hover:border-white/10 hover:bg-white/5',
                    isSelected && 'border-quantum-cyan/40 bg-quantum-cyan/5',
                    isOverlaid && 'border-quantum-blue/30',
                  )}
                  title={isOverlaid ? '双击取消 K 线叠加' : '双击叠加到 K 线'}
                >
                  <div className="flex flex-1 flex-col gap-0.5">
                    <div className="flex items-center gap-1.5">
                      <MousePointer2 className="h-2.5 w-2.5 text-text-secondary opacity-0 transition-opacity group-hover:opacity-100" />
                      <span className={cn('text-text-primary', isSelected && 'text-quantum-cyan')}>{s.name}</span>
                    </div>
                    {s.description && (
                      <span className="pl-4 text-[9px] text-text-secondary">{s.description}</span>
                    )}
                  </div>

                  <div className="flex items-center gap-1.5">
                    {/* 叠加状态指示器 */}
                    {isOverlaid && (
                      <span
                        className={cn(
                          'flex items-center gap-0.5 rounded px-1 py-0.5 text-[9px]',
                          isSelected
                            ? 'bg-quantum-cyan/15 text-quantum-cyan'
                            : 'bg-quantum-blue/15 text-quantum-blue-light',
                        )}
                      >
                        <Layers className="h-2 w-2" />
                        叠加中
                      </span>
                    )}

                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleGenerateSignals(s.name);
                      }}
                      disabled={isGenerating || !symbol}
                      className="flex items-center gap-0.5 rounded border border-border px-1.5 py-0.5 text-[9px] text-text-secondary transition-colors hover:border-quantum-cyan/50 hover:text-quantum-cyan disabled:opacity-50"
                      title="生成信号"
                    >
                      {isGenerating ? (
                        <Loader2 className="h-2 w-2 animate-spin" />
                      ) : (
                        <Play className="h-2 w-2" />
                      )}
                      信号
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* 叠加提示 */}
        {overlaidStrategies.length > 0 && (
          <div className="mt-1.5 flex items-center gap-1 border-t border-border pt-1.5 text-[9px] text-text-secondary">
            <Eye className="h-2.5 w-2.5 text-quantum-blue-light" />
            <span>已叠加：{overlaidStrategies.join(', ')}</span>
          </div>
        )}
      </section>

      {/* 信号生成结果 */}
      {signalStats && (
        <section className="rounded-md border border-quantum-cyan/30 bg-quantum-cyan/5 p-2">
          <div className="mb-1 flex items-center justify-between border-b border-quantum-cyan/20 pb-1">
            <span className="font-display text-[10px] font-semibold text-quantum-cyan">
              信号结果 · {selectedStrategy}
            </span>
            <span className="font-mono text-[9px] text-text-secondary">{signalStats.total} 根 K 线</span>
          </div>
          <div className="grid grid-cols-3 gap-1.5 font-mono text-[10px]">
            <div className="rounded bg-up/10 px-1.5 py-1 text-center text-up">
              买入 {signalStats.buy}
            </div>
            <div className="rounded bg-down/10 px-1.5 py-1 text-center text-down">
              卖出 {signalStats.sell}
            </div>
            <div className="rounded bg-white/5 px-1.5 py-1 text-center text-text-secondary">
              观望 {signalStats.hold}
            </div>
          </div>
        </section>
      )}

      {/* 信号规则列表 */}
      {rules.length > 0 && (
        <section className="rounded-md border border-border bg-deep-space/40 p-2">
          <div className="mb-1.5 flex items-center justify-between border-b border-border pb-1">
            <span className="font-display text-[10px] font-semibold text-text-secondary">信号规则</span>
            <span className="font-mono text-[9px] text-text-secondary">{rules.length} 条</span>
          </div>
          <div className="flex max-h-32 flex-col gap-1 overflow-y-auto">
            {rules.map((rule, idx) => {
              const r = rule as { id?: string; name?: string; direction?: string };
              return (
                <div
                  key={r.id ?? idx}
                  className="flex items-center justify-between rounded bg-deep-space-2/40 px-2 py-1 font-mono text-[10px]"
                >
                  <span className="text-text-primary">{r.name ?? r.id ?? `规则 ${idx + 1}`}</span>
                  {r.direction && (
                    <span
                      className={cn(
                        'rounded px-1 text-[9px]',
                        r.direction === 'buy'
                          ? 'bg-up/20 text-up'
                          : r.direction === 'sell'
                            ? 'bg-down/20 text-down'
                            : 'bg-white/10 text-text-secondary',
                      )}
                    >
                      {r.direction}
                    </span>
                  )}
                </div>
              );
            })}
          </div>
        </section>
      )}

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

export default FeatureContent