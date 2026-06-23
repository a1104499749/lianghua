/**
 * ListSkeleton — 列表骨架屏
 *
 * 模拟 N 行列表项的加载状态。
 * 每行是一个统一高度的圆角矩形，带轻微的宽度变化，模拟真实列表项的视觉节奏。
 */

import { cn } from '@shared/utils/cn';
import { Skeleton } from './Skeleton';

export interface ListSkeletonProps {
  /** 列表项数量，默认 5 */
  count?: number;
  /** 单项高度（px），默认 40 */
  itemHeight?: number;
  /** 自定义 className */
  className?: string;
}

/** 稳定的宽度比例序列 */
const WIDTH_RATIOS = ['100%', '92%', '85%', '96%', '88%'];

export function ListSkeleton({ count = 5, itemHeight = 40, className }: ListSkeletonProps) {
  return (
    <div
      className={cn('space-y-2', className)}
      role="status"
      aria-label="加载中"
    >
      {Array.from({ length: count }).map((_, i) => (
        <Skeleton
          key={i}
          className="rounded-md"
          style={{
            height: itemHeight,
            width: WIDTH_RATIOS[i % WIDTH_RATIOS.length],
          }}
        />
      ))}
    </div>
  );
}

export default ListSkeleton;
