/**
 * KLineSkeleton — K 线区域骨架屏
 *
 * 数据资产状态驱动：当 K 线数据 loading/stale 时显示骨架屏，
 * ready 时由父组件渲染真实图表。
 *
 * 三级骨架体系：
 *   - 主图区域：模拟 K 线柱状图的脉冲占位
 *   - 副图区域：模拟成交量/指标的脉冲占位
 *   - 工具栏：模拟周期切换按钮的脉冲占位
 *
 * 柱高使用确定性伪随机序列，避免每次渲染高度跳动。
 */

import { Skeleton } from '@shared/components/ui/Skeleton';
import { cn } from '@shared/utils/cn';

interface KLineSkeletonProps {
  className?: string;
  style?: React.CSSProperties;
  /** 显示加载消息 */
  message?: string;
  /** 显示进度（0-1） */
  progress?: number;
}

/** 确定性伪随机序列（线性同余），避免每次渲染柱高跳动 */
function createSeededRandom(seed: number) {
  let s = seed;
  return () => {
    s = (s * 1664525 + 1013904223) & 0xffffffff;
    return (s >>> 0) / 0xffffffff;
  };
}

/** 预生成主图柱高序列（20根） */
const MAIN_BAR_HEIGHTS: number[] = (() => {
  const rng = createSeededRandom(42);
  return Array.from({ length: 20 }, (_, i) => {
    const h = 30 + Math.sin(i * 0.7) * 20 + rng() * 30;
    return Math.max(20, h);
  });
})();

/** 预生成成交量柱高序列（20根） */
const VOLUME_BAR_HEIGHTS: number[] = (() => {
  const rng = createSeededRandom(137);
  return Array.from({ length: 20 }, (_, i) => {
    const h = 20 + Math.cos(i * 0.5) * 15 + rng() * 20;
    return Math.max(10, h);
  });
})();

/** K 线主图骨架（模拟 K 线柱） */
function KLineBarsSkeleton() {
  return (
    <div className="flex h-full items-end gap-[2px] px-2 pb-2">
      {MAIN_BAR_HEIGHTS.map((h, i) => (
        <div
          key={i}
          className="flex flex-1 flex-col items-center justify-end"
          style={{ height: '100%' }}
        >
          <div
            className="w-full animate-pulse rounded-sm bg-primary/20"
            style={{ height: `${h}%` }}
          />
        </div>
      ))}
    </div>
  );
}

/** 成交量副图骨架 */
function VolumeSkeleton() {
  return (
    <div className="flex h-full items-end gap-[2px] px-2 pb-1">
      {VOLUME_BAR_HEIGHTS.map((h, i) => (
        <div
          key={i}
          className="flex-1 animate-pulse rounded-sm bg-muted-foreground/20"
          style={{ height: `${h}%` }}
        />
      ))}
    </div>
  );
}

/** 工具栏骨架 */
function ToolbarSkeleton() {
  return (
    <div className="flex items-center gap-2 px-2 py-1">
      {Array.from({ length: 8 }).map((_, i) => (
        <Skeleton key={i} className="h-6 w-12" />
      ))}
    </div>
  );
}

export function KLineSkeleton({ className, style, message, progress }: KLineSkeletonProps) {
  return (
    <div className={cn('flex h-full flex-col gap-1', className)} style={style}>
      {/* 工具栏 */}
      <ToolbarSkeleton />

      {/* 主图区域 */}
      <div className="relative flex-1 overflow-hidden rounded-md border border-border/40 bg-card/30">
        <KLineBarsSkeleton />

        {/* 加载消息浮层 */}
        {message && (
          <div className="absolute inset-0 flex items-center justify-center">
            <div className="flex flex-col items-center gap-2 rounded-lg bg-background/80 px-4 py-2 backdrop-blur-sm">
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <span className="inline-block h-3 w-3 animate-spin rounded-full border-2 border-primary border-t-transparent" />
                {message}
              </div>
              {progress !== undefined && progress > 0 && (
                <div className="h-1 w-32 overflow-hidden rounded-full bg-muted">
                  <div
                    className="h-full bg-primary transition-all duration-300"
                    style={{ width: `${Math.round(progress * 100)}%` }}
                  />
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* 副图区域（成交量） */}
      <div className="h-[80px] overflow-hidden rounded-md border border-border/40 bg-card/30">
        <VolumeSkeleton />
      </div>

      {/* 底部信息栏骨架 */}
      <div className="flex items-center gap-4 px-2 py-1">
        <Skeleton className="h-4 w-20" />
        <Skeleton className="h-4 w-16" />
        <Skeleton className="h-4 w-16" />
        <Skeleton className="h-4 w-24" />
      </div>
    </div>
  );
}
