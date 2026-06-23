/**
 * FactorSkeleton — 因子面板骨架屏
 *
 * Phase 2 核心骨架屏组件，模拟完整因子分析面板的加载状态：
 *   - 左侧：因子列表（10 行，每行名称 + 数值骨架）
 *   - 右侧：因子详情
 *     - 因子名称标题
 *     - IC/IR/胜率 指标卡片（3 个）
 *     - 衰减分析图表骨架
 *     - 分层回测图表骨架
 *     - 相关性分析表格骨架
 *
 * 设计要点：
 *   - 两栏响应式布局（移动端单列，桌面端两栏）
 *   - 使用 FadeIn 动画入场
 *   - 列表行高度与真实因子行视觉对齐
 *   - 图表骨架使用渐变 + 网格线模拟图表轮廓
 */

import { FadeIn, Skeleton } from '@shared/components/ui';
import { cn } from '@shared/utils/cn';
import type React from 'react';

export interface FactorSkeletonProps {
  /** 自定义 className */
  className?: string;
  /** 因子列表行数，默认 10 */
  listCount?: number;
}

/** 稳定的行宽度比例（避免 Math.random 导致测试不稳定） */
const NAME_WIDTHS = ['60%', '72%', '55%', '68%', '58%', '70%', '63%', '52%', '66%', '75%'];
const VALUE_WIDTHS = ['25%', '20%', '28%', '22%', '30%', '18%', '24%', '26%', '21%', '23%'];

export const FactorSkeleton: React.FC<FactorSkeletonProps> = ({
  className,
  listCount = 10,
}) => {
  return (
    <FadeIn>
      <div
        className={cn('flex h-full w-full flex-col gap-2 md:flex-row', className)}
        role="status"
        aria-label="因子数据加载中"
        data-testid="factor-skeleton"
      >
        {/* ── 左侧：因子列表 ── */}
        <div
          className="flex w-full flex-col gap-2 rounded-md border border-border bg-deep-space/40 p-2 md:w-1/3"
          data-testid="factor-skeleton-list"
        >
          {/* 列表标题 */}
          <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
            <Skeleton className="h-3 w-16" />
            <Skeleton className="h-3 w-12" />
          </div>
          {/* 因子行列表 */}
          <div className="flex flex-col gap-1">
            {Array.from({ length: listCount }).map((_, i) => (
              <div
                key={i}
                className="flex items-center justify-between rounded bg-deep-space-2/40 px-2 py-1"
              >
                <Skeleton
                  className="h-3 rounded"
                  style={{ width: NAME_WIDTHS[i % NAME_WIDTHS.length] }}
                />
                <div className="flex items-center gap-1">
                  <Skeleton
                    className="h-3 rounded"
                    style={{ width: VALUE_WIDTHS[i % VALUE_WIDTHS.length] }}
                  />
                  <Skeleton className="h-4 w-10 rounded" />
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* ── 右侧：因子详情 ── */}
        <div
          className="flex w-full flex-col gap-2 md:w-2/3"
          data-testid="factor-skeleton-detail"
        >
          {/* 因子名称标题 */}
          <div className="rounded-md border border-border bg-deep-space/40 p-2">
            <Skeleton className="mb-1 h-4 w-32" />
            <Skeleton className="h-2 w-24" />
          </div>

          {/* 指标卡片（3 个：IC / IR / 胜率） */}
          <div
            className="grid grid-cols-3 gap-2"
            data-testid="factor-skeleton-metrics"
          >
            {Array.from({ length: 3 }).map((_, i) => (
              <div
                key={i}
                className="rounded-md border border-border bg-deep-space/40 p-2"
              >
                <Skeleton className="mb-1.5 h-2 w-10" />
                <Skeleton className="mb-1 h-5 w-14" />
                <Skeleton className="h-2 w-12" />
              </div>
            ))}
          </div>

          {/* 衰减分析图表骨架 */}
          <ChartSkeleton label="衰减分析" data-testid="factor-skeleton-decay" />

          {/* 分层回测图表骨架 */}
          <ChartSkeleton label="分层回测" data-testid="factor-skeleton-layered" />

          {/* 相关性分析表格骨架 */}
          <TableSkeleton />
        </div>
      </div>
    </FadeIn>
  );
};

// ── 子组件：图表骨架 ────────────────────────────────────

interface ChartSkeletonProps {
  label: string;
  'data-testid'?: string;
}

const ChartSkeleton: React.FC<ChartSkeletonProps> = ({ label, 'data-testid': testId }) => {
  // 生成 20 个柱体高度（确定性序列）
  const bars = Array.from({ length: 20 }, (_, i) => {
    const base = 30 + ((i * 17) % 50) + ((i * 11) % 20);
    return Math.min(90, base);
  });

  return (
    <div
      className="rounded-md border border-border bg-deep-space/40 p-2"
      data-testid={testId}
      aria-label={`${label}图表加载中`}
    >
      <Skeleton className="mb-2 h-3 w-20" />
      <div className="relative h-28 overflow-hidden rounded bg-deep-space-2/30">
        {/* 网格线 */}
        <div className="absolute inset-0 flex flex-col justify-between py-1 opacity-30">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="h-px w-full bg-border/30" />
          ))}
        </div>
        {/* 柱体 */}
        <div className="absolute inset-0 flex items-end justify-around px-2 pb-0">
          {bars.map((h, i) => (
            <Skeleton
              key={i}
              className="w-1.5 rounded-t-sm"
              style={{ height: `${h}%` }}
            />
          ))}
        </div>
      </div>
    </div>
  );
};

// ── 子组件：表格骨架 ────────────────────────────────────

const TableSkeleton: React.FC = () => {
  // 表头 4 列
  const colWidths = ['25%', '25%', '25%', '25%'];
  // 5 行数据
  const rowCount = 5;

  return (
    <div
      className="rounded-md border border-border bg-deep-space/40 p-2"
      data-testid="factor-skeleton-table"
    >
      <Skeleton className="mb-2 h-3 w-24" />
      {/* 表头 */}
      <div className="mb-1 flex gap-1 border-b border-border pb-1">
        {colWidths.map((w, i) => (
          <Skeleton key={`th-${i}`} className="h-2.5" style={{ width: w }} />
        ))}
      </div>
      {/* 数据行 */}
      <div className="flex flex-col gap-1">
        {Array.from({ length: rowCount }).map((_, rowIdx) => (
          <div key={`row-${rowIdx}`} className="flex gap-1 py-0.5">
            {colWidths.map((w, colIdx) => (
              <Skeleton
                key={`cell-${rowIdx}-${colIdx}`}
                className="h-2.5"
                style={{
                  width: w,
                  opacity: 0.6 + ((rowIdx + colIdx) % 3) * 0.15,
                }}
              />
            ))}
          </div>
        ))}
      </div>
    </div>
  );
};

export default FactorSkeleton;
