/**
 * KLineSkeleton — K 线区域骨架屏
 *
 * Phase 1 核心骨架屏组件，模拟完整 K 线图表区域的加载状态：
 *   - 顶部：工具栏骨架（指标按钮 + 周期按钮 + 设置按钮占位）
 *   - 中部：K 线主图骨架（渐变背景模拟 K 线轮廓 + 网格线效果）
 *   - 底部：成交量副图骨架（高度约为主图的 1/4）
 *
 * 设计要点：
 *   - 主图使用从左到右的渐变 + 竖线网格，模拟 K 线柱体的视觉节奏
 *   - 副图类似但更矮，模拟成交量柱状
 *   - 整体带 fade-in 动画，入场柔和
 *   - 高度可配置，默认撑满容器
 */

import { cn } from '@shared/utils/cn';
import { FadeIn, Skeleton } from '@shared/components/ui';
import type React from 'react';

export interface KLineSkeletonProps {
  /** 整体高度（px），默认 100% 撑满父容器 */
  height?: number | string;
  /** 是否显示成交量副图，默认 true */
  showVolume?: boolean;
  /** 自定义 className */
  className?: string;
}

export const KLineSkeleton: React.FC<KLineSkeletonProps> = ({
  height = '100%',
  showVolume = true,
  className,
}) => {
  return (
    <FadeIn>
      <div
        className={cn('flex h-full w-full flex-col gap-2', className)}
        style={{ height }}
        role="status"
        aria-label="K线加载中"
        data-testid="kline-skeleton"
      >
        {/* ── 工具栏骨架 ── */}
        <div className="flex items-center gap-2 rounded-md bg-deep-space/60 p-1.5">
          {/* 左侧指标按钮组（模拟两行紧凑布局） */}
          <div className="flex flex-col gap-0.5">
            <div className="flex gap-0.5">
              {Array.from({ length: 8 }).map((_, i) => (
                <Skeleton key={`ind-1-${i}`} className="h-4 w-8 rounded" />
              ))}
            </div>
            <div className="flex gap-0.5">
              {Array.from({ length: 8 }).map((_, i) => (
                <Skeleton key={`ind-2-${i}`} className="h-4 w-8 rounded" />
              ))}
            </div>
          </div>

          {/* 中间分隔 */}
          <div className="mx-1 h-6 w-px bg-border/40" />

          {/* 右侧周期按钮组 + 设置按钮 */}
          <div className="flex flex-1 items-center justify-between gap-2">
            <div className="flex gap-0.5">
              {Array.from({ length: 6 }).map((_, i) => (
                <Skeleton key={`period-${i}`} className="h-5 w-10 rounded" />
              ))}
            </div>
            <Skeleton className="h-6 w-14 rounded" />
          </div>
        </div>

        {/* ── K 线主图 + 副图容器 ── */}
        <div className="relative flex flex-1 flex-col overflow-hidden rounded-md border border-border/40 bg-deep-space/40">
          {/* 网格线背景（横 + 纵） */}
          <KLineGridLines />

          {/* 主图区域（渐变 K 线轮廓） */}
          <div className="relative flex-1 overflow-hidden">
            <KLineCandlesSkeleton />
            {/* 右侧价格轴占位线 */}
            <div className="absolute right-0 top-0 h-full w-12 bg-gradient-to-l from-deep-space/80 to-transparent" />
          </div>

          {/* 主副图分隔线 */}
          {showVolume && (
            <div className="h-px w-full bg-border/30" />
          )}

          {/* 成交量副图区域（约为主图的 1/4） */}
          {showVolume && (
            <div className="relative h-1/4 min-h-[60px] overflow-hidden">
              <VolumeBarsSkeleton />
              {/* 右侧成交量轴占位 */}
              <div className="absolute right-0 top-0 h-full w-12 bg-gradient-to-l from-deep-space/80 to-transparent" />
            </div>
          )}

          {/* 底部时间轴占位 */}
          <div className="h-5 w-full border-t border-border/30 bg-deep-space/60">
            <div className="flex h-full items-center justify-around px-4">
              {Array.from({ length: 5 }).map((_, i) => (
                <Skeleton key={`time-${i}`} className="h-2 w-10 rounded" />
              ))}
            </div>
          </div>
        </div>
      </div>
    </FadeIn>
  );
};

// ── 子组件：网格线背景 ────────────────────────────────────

const KLineGridLines: React.FC = () => (
  <div
    className="pointer-events-none absolute inset-0 opacity-30"
    aria-hidden="true"
  >
    {/* 横向网格线（4 条） */}
    <div className="absolute inset-0 flex flex-col justify-between py-2">
      {Array.from({ length: 5 }).map((_, i) => (
        <div key={`h-${i}`} className="h-px w-full bg-border/30" />
      ))}
    </div>
    {/* 纵向网格线（6 条，均匀分布） */}
    <div className="absolute inset-0 flex justify-between px-2">
      {Array.from({ length: 7 }).map((_, i) => (
        <div key={`v-${i}`} className="h-full w-px bg-border/20" />
      ))}
    </div>
  </div>
);

// ── 子组件：K 线柱体骨架（渐变轮廓） ─────────────────────

const KLineCandlesSkeleton: React.FC = () => {
  // 生成 40 根模拟 K 线，高度随机变化，形成类似真实 K 线的轮廓
  const candles = Array.from({ length: 40 }, (_, i) => {
    // 使用确定性的高度序列，避免 Math.random 导致测试不稳定
    // 模拟上升-震荡-下降的走势
    const phase = i / 40;
    let baseHeight: number;
    if (phase < 0.3) {
      // 上升段：从 40% 升到 80%
      baseHeight = 40 + (phase / 0.3) * 40;
    } else if (phase < 0.6) {
      // 震荡段：70-85%
      baseHeight = 70 + Math.sin(i * 0.8) * 15;
    } else {
      // 下降段：从 75% 降到 30%
      baseHeight = 75 - ((phase - 0.6) / 0.4) * 45;
    }
    // 上下影线高度（在 baseHeight 上下波动）
    const wickTop = Math.min(95, baseHeight + 5 + (i % 5) * 2);
    const wickBottom = Math.max(5, baseHeight - 5 - (i % 3) * 2);
    const bodyHeight = Math.max(4, Math.abs(wickTop - wickBottom) * 0.6);
    const bodyTop = wickTop - (wickTop - wickBottom) * 0.3 - bodyHeight / 2;
    const isUp = i % 3 !== 0; // 2/3 阳线，1/3 阴线

    return { index: i, wickTop, wickBottom, bodyTop, bodyHeight, isUp };
  });

  return (
    <div
      className="absolute inset-0 flex items-end justify-around px-6 pb-0"
      aria-hidden="true"
    >
      {candles.map((c) => (
        <div key={c.index} className="relative flex h-full items-center justify-center">
          {/* 影线（细线） */}
          <div
            className={cn(
              'absolute w-px animate-pulse',
              c.isUp ? 'bg-up/40' : 'bg-down/40',
            )}
            style={{
              top: `${100 - c.wickTop}%`,
              height: `${c.wickTop - c.wickBottom}%`,
            }}
          />
          {/* 实体（粗线） */}
          <div
            className={cn(
              'absolute w-1.5 animate-pulse rounded-sm',
              c.isUp ? 'bg-up/30' : 'bg-down/30',
            )}
            style={{
              top: `${100 - c.bodyTop - c.bodyHeight / 2}%`,
              height: `${c.bodyHeight}%`,
            }}
          />
        </div>
      ))}
    </div>
  );
};

// ── 子组件：成交量柱状骨架 ──────────────────────────────

const VolumeBarsSkeleton: React.FC = () => {
  // 生成 40 根成交量柱，高度与 K 线对应但更随机
  const bars = Array.from({ length: 40 }, (_, i) => {
    // 确定性高度序列
    const base = 30 + ((i * 13) % 50) + ((i * 7) % 20);
    const height = Math.min(90, base);
    const isUp = i % 3 !== 0;
    return { index: i, height, isUp };
  });

  return (
    <div
      className="absolute inset-0 flex items-end justify-around px-6"
      aria-hidden="true"
    >
      {bars.map((b) => (
        <div
          key={b.index}
          className={cn(
            'w-1.5 animate-pulse rounded-t-sm',
            b.isUp ? 'bg-up/25' : 'bg-down/25',
          )}
          style={{ height: `${b.height}%` }}
        />
      ))}
    </div>
  );
};

export default KLineSkeleton;
