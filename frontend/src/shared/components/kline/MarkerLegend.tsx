/**
 * MarkerLegend — markers 图例（按来源筛选）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §5.2.2
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §10.1
 *
 * 显示 6 个来源的 marker 图例，支持点击切换筛选状态。
 * 筛选状态存储在 useKLineLayoutStore.markerFilters。
 */

import { useKLineLayoutStore } from '@shared/store/useKLineLayoutStore';
import { ALL_MARKER_SOURCES, MARKER_SOURCE_CONFIG, type MarkerSource } from '@shared/types/kline';
import { cn } from '@shared/utils/cn';
import type React from 'react';

export interface MarkerLegendProps {
  /** 各来源的 marker 数量（可选，显示在图例中） */
  counts?: Partial<Record<MarkerSource, number>>;
  /** 自定义类名 */
  className?: string;
  /** 是否显示数量 */
  showCounts?: boolean;
}

export const MarkerLegend: React.FC<MarkerLegendProps> = ({ counts, className, showCounts = true }) => {
  const markerFilters = useKLineLayoutStore((s) => s.markerFilters);
  const toggleMarkerFilter = useKLineLayoutStore((s) => s.toggleMarkerFilter);

  return (
    <div
      className={cn(
        'flex h-auto w-full flex-wrap items-center gap-1.5 rounded-md border border-border bg-deep-space/40 px-2 py-1.5',
        className,
      )}
    >
      <span className="shrink-0 text-[10px] text-text-secondary">Markers:</span>
      {ALL_MARKER_SOURCES.map((source) => {
        const config = MARKER_SOURCE_CONFIG[source];
        const enabled = markerFilters[source];
        const count = counts?.[source] ?? 0;

        return (
          <button
            key={source}
            type="button"
            onClick={() => toggleMarkerFilter(source)}
            className={cn(
              'flex h-auto items-center gap-1 rounded px-1.5 py-0.5 text-[10px] transition-all',
              enabled
                ? 'bg-white/10 text-text-primary'
                : 'bg-transparent text-text-secondary opacity-50 hover:opacity-80',
            )}
            title={`${config.label} (${enabled ? '已启用' : '已禁用'})`}
          >
            <span className="h-2 w-2 shrink-0 rounded-full" style={{ backgroundColor: config.color }} />
            <span>{config.label}</span>
            {showCounts && count > 0 && <span className="font-mono text-[9px] text-text-secondary">({count})</span>}
          </button>
        );
      })}
    </div>
  );
};

export default MarkerLegend;
