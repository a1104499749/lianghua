/**
 * QuantumText — 渐变文字（品牌特色）
 */

import { cn } from '@shared/utils/cn';
import * as React from 'react';

export interface QuantumTextProps extends React.HTMLAttributes<HTMLSpanElement> {
  /** 是否启用动画（默认 false） */
  animated?: boolean;
  /** 字体类型（display 用 Orbitron，更大更醒目） */
  as?: 'span' | 'div' | 'h1' | 'h2' | 'h3' | 'p';
}

export const QuantumText = React.forwardRef<HTMLSpanElement, QuantumTextProps>(
  ({ className, animated = false, as: Comp = 'span', children, ...props }, ref) => (
    <Comp
      // @ts-expect-error - dynamic component ref typing
      ref={ref}
      className={cn('text-quantum-gradient', animated && 'animate-gradient-shift', className)}
      style={{
        backgroundSize: animated ? '200% 200%' : undefined,
        ...props.style,
      }}
      {...props}
    >
      {children}
    </Comp>
  ),
);
QuantumText.displayName = 'QuantumText';
