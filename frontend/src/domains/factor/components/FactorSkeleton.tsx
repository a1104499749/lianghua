/**
 * FactorSkeleton — 因子区域骨架屏
 *
 * 数据资产状态驱动：当因子数据 loading/stale 时显示骨架屏，
 * ready 时由父组件渲染真实因子列表。
 *
 * 三级骨架体系（对齐 FeatureContent 布局）：
 *   - 头部：因子筛选与分析标题占位
 *   - 筛选器：分类标签脉冲占位
 *   - 因子列表：因子项脉冲占位（名称 + 分类 + 操作按钮）
 *
 * 进度浮层：当 LoadingStateBus 报告进度时，叠加进度条 + 消息。
 */

import { Skeleton } from '@shared/components/ui/Skeleton';
import { cn } from '@shared/utils/cn';

interface FactorSkeletonProps {
  className?: string;
  style?: React.CSSProperties;
  /** 显示加载消息 */
  message?: string;
  /** 显示进度（0-1） */
  progress?: number;
}

/** 头部骨架（标题 + 副标题） */
function HeaderSkeleton() {
  return (
    <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
      <Skeleton className="h-4 w-4 rounded" />
      <div className="flex flex-col gap-1">
        <Skeleton className="h-3 w-28" />
        <Skeleton className="h-2 w-40" />
      </div>
    </div>
  );
}

/** 筛选器骨架（分类标签） */
function FilterSkeleton() {
  return (
    <section className="rounded-md border border-border bg-deep-space/40 p-2">
      <div className="flex flex-wrap items-center gap-1.5">
        <Skeleton className="h-3 w-10" />
        {Array.from({ length: 6 }).map((_, i) => (
          <Skeleton key={i} className="h-4 w-12 rounded" />
        ))}
      </div>
    </section>
  );
}

/** 因子列表骨架（模拟因子项） */
function FactorListSkeleton() {
  // 模拟 8 个因子项
  const items = Array.from({ length: 8 }, (_, i) => ({
    nameWidth: 60 + ((i * 13) % 40),
    catWidth: 30 + ((i * 7) % 20),
  }));

  return (
    <section className="relative rounded-md border border-border bg-deep-space/40 p-2">
      <div className="mb-1.5 flex items-center justify-between border-b border-border pb-1">
        <Skeleton className="h-3 w-16" />
        <Skeleton className="h-2 w-12" />
      </div>
      <div className="flex max-h-48 flex-col gap-1">
        {items.map((item, i) => (
          <div
            key={i}
            className="flex items-center justify-between rounded bg-deep-space-2/40 px-2 py-1"
          >
            <Skeleton className="h-2.5" style={{ width: `${item.nameWidth}px` }} />
            <Skeleton className="h-3 w-8 rounded" />
            <Skeleton className="h-4 w-10 rounded" />
          </div>
        ))}
      </div>

      {/* 加载消息浮层 */}
    </section>
  );
}

/** 批量操作骨架 */
function BatchActionsSkeleton() {
  return (
    <div className="flex flex-wrap gap-1.5">
      {Array.from({ length: 4 }).map((_, i) => (
        <Skeleton key={i} className="h-6 w-20 rounded" />
      ))}
    </div>
  );
}

export function FactorSkeleton({ className, style, message, progress }: FactorSkeletonProps) {
  return (
    <div className={cn('relative flex h-auto w-full flex-col gap-2 p-2', className)} style={style}>
      <HeaderSkeleton />
      <FilterSkeleton />
      <FactorListSkeleton />
      <BatchActionsSkeleton />

      {/* 加载消息浮层（叠加在列表上） */}
      {message && (
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
          <div className="flex flex-col items-center gap-2 rounded-lg bg-background/80 px-4 py-2 backdrop-blur-sm">
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <span className="inline-block h-3 w-3 animate-spin rounded-full border-2 border-quantum-purple border-t-transparent" />
              {message}
            </div>
            {progress !== undefined && progress > 0 && (
              <div className="h-1 w-32 overflow-hidden rounded-full bg-muted">
                <div
                  className="h-full bg-quantum-purple transition-all duration-300"
                  style={{ width: `${Math.round(progress * 100)}%` }}
                />
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
