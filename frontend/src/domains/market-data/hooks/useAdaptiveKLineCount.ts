/**
 * useAdaptiveKLineCount — 窗口自适应 K 线拉取条数
 *
 * 根据容器宽度和每根 K 线所占像素，动态计算当前视口应加载的条数，
 * 避免一次性拉取过多数据，也避免数据不足导致缩放时空白。
 *
 * 计算逻辑：
 * - 每根 K 线约占用 8px（含间距），加上 2 倍缓冲
 * - 结果按周期裁剪到合理区间
 *
 * v3.7 L1 修复（UI 布局重构后）：
 * - 新增 count 离散化：相邻 count 视为相同，避免 query key 抖动
 * - 根因：自然滚动流布局下滚动条占位导致 width ±1px 抖动
 *   → ResizeObserver 反复触发 → count 抖动 → React Query key 抖动
 *   → 1 秒内 40+ 次拉线（INFO 日志爆炸）
 * - 修复策略：count 变化 < 1 视为相同，不触发 setState
 */

import { useCallback, useLayoutEffect, useState } from 'react';
import type { KLinePeriod } from '../types/KLinePeriod';

const BAR_WIDTH_PX = 8;
const BUFFER_FACTOR = 2;

function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value));
}

function getBounds(period: KLinePeriod): { min: number; max: number } {
  if (['K_WEEK', 'K_MON', 'K_QUARTER', 'K_YEAR'].includes(period)) {
    return { min: 100, max: 5000 };
  }
  if (period === 'K_DAY') {
    return { min: 200, max: 2000 };
  }
  return { min: 500, max: 3000 };
}

export function useAdaptiveKLineCount(containerRef: React.RefObject<HTMLElement | null>, period: KLinePeriod): number {
  const [count, setCount] = useState<number>(() => getBounds(period).min);

  const compute = useCallback(() => {
    const el = containerRef.current;
    if (!el) return;
    const width = el.clientWidth;
    if (width <= 0) return;
    const visibleBars = Math.ceil(width / BAR_WIDTH_PX);
    const withBuffer = visibleBars * BUFFER_FACTOR;
    const bounds = getBounds(period);
    const newCount = clamp(withBuffer, bounds.min, bounds.max);
    // L1 修复：使用 setState 函数式更新，count 变化 < 1 视为相同
    // 这样滚动条占位导致的 ±1px 宽度抖动不会触发 React Query key 变化
    setCount((prev) => (Math.abs(newCount - prev) < 1 ? prev : newCount));
  }, [period]);

  useLayoutEffect(() => {
    const el = containerRef.current;
    if (!el) return undefined;

    // 初始计算
    compute();

    // ResizeObserver 实时监测容器尺寸变化
    const ro = new ResizeObserver(() => compute());
    ro.observe(el);

    // 兜底：窗口尺寸变化也可能触发
    const onResize = () => compute();
    window.addEventListener('resize', onResize);

    return () => {
      ro.disconnect();
      window.removeEventListener('resize', onResize);
    };
  }, [compute]);

  return count;
}
