/**
 * CardSkeleton — 卡片骨架屏
 *
 * 模拟一张卡片的加载状态：卡片形状 + 可选标题 + N 行内容行。
 * 遵循 shadcn/ui 风格，与 Card 组件视觉对齐。
 */

import { cn } from '@shared/utils/cn';
import { Skeleton } from './Skeleton';

export interface CardSkeletonProps {
  /** 内容行数，默认 3 */
  lines?: number;
  /** 是否显示标题行，默认 true */
  hasHeader?: boolean;
  /** 自定义 className */
  className?: string;
}

/**
 * 根据索引生成稳定的宽度比例（0.7 ~ 1.0），避免使用 Math.random 导致测试不稳定 */
function widthRatio(index: number): string {
  // 使用简单的伪随机序列（确定性，保证同一 index 始终得到同一比例）
  const ratios = ['100%', '85%', '92%', '78%', '95%', '70%', '88%', '80%', '93%', '75%'];
  return ratios[index % ratios.length];
}

export function CardSkeleton({ lines = 3, hasHeader = true, className }: CardSkeletonProps) {
  return (
    <div
      className={cn(
        'rounded-lg border border-border bg-card p-6 shadow-card',
        className,
      )}
      role="status"
      aria-label="加载中"
    >
      {hasHeader && (
        <div className="mb-4 space-y-2">
          <Skeleton className="h-5 w-2/3" />
          <Skeleton className="h-3 w-1/2" />
        </div>
      )}
      <div className="space-y-2">
        {Array.from({ length: lines }).map((_, i) => (
          <Skeleton
            key={i}
            className="h-3"
            style={{ width: widthRatio(i) }}
          />
        ))}
      </div>
    </div>
  );
}

export default CardSkeleton;
