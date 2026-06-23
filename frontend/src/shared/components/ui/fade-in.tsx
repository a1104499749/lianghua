/**
 * FadeIn — 淡入动画容器
 *
 * 子元素挂载时执行：
 *   - opacity: 0 → 1
 *   - transform: translateY(4px) → 0
 *   - duration: 200ms, ease-out
 *
 * 纯 CSS 动画实现，不依赖任何动画库。
 * 可通过 delay 控制延迟入场，常用于列表逐项淡入。
 */

import { cn } from '@shared/utils/cn';
import type React from 'react';

export interface FadeInProps {
  children: React.ReactNode;
  /** 延迟时间（毫秒），默认 0 */
  delay?: number;
  /** 自定义 className */
  className?: string;
}

export const FadeIn: React.FC<FadeInProps> = ({ children, delay = 0, className }) => {
  return (
    <div
      className={cn('animate-fade-in', className)}
      style={{
        animationDelay: `${delay}ms`,
        animationFillMode: 'both',
      }}
    >
      {children}
    </div>
  );
};

export default FadeIn;
