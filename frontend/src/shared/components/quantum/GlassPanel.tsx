/**
 * GlassPanel — 玻璃态面板（subtle backdrop blur）
 *
 * 替代厚重毛玻璃，保持信息密度。
 */

import { cn } from '@shared/utils/cn';
import * as React from 'react';

export interface GlassPanelProps extends React.HTMLAttributes<HTMLDivElement> {
  /** 玻璃强度（subtle 默认 / strong 模态用） */
  intensity?: 'subtle' | 'strong';
  /** 量子光晕变体 */
  glow?: 'none' | 'blue' | 'purple' | 'green' | 'red';
}

export const GlassPanel = React.forwardRef<HTMLDivElement, GlassPanelProps>(
  ({ className, intensity = 'subtle', glow = 'none', ...props }, ref) => (
    <div
      ref={ref}
      className={cn(
        'rounded-lg border border-white/10',
        intensity === 'subtle' ? 'glass' : 'glass-strong',
        glow === 'blue' && 'glow-blue',
        glow === 'purple' && 'glow-purple',
        glow === 'green' && 'glow-green',
        glow === 'red' && 'glow-red',
        className,
      )}
      {...props}
    />
  ),
);
GlassPanel.displayName = 'GlassPanel';
