/**
 * ResonanceBanner — 多周期共振信号横幅
 *
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §5.2.3
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §6.1 场景3
 *
 * 视觉设计：
 *   - 共振买入：橙色标签 "🔔 多周期共振买入（强信号）"
 *   - 共振卖出：橙色标签 "🔔 多周期共振卖出（强信号）"
 *   - 无共振：不显示
 *
 * 交互：
 *   - 点击标签，展开详情浮窗（各周期评分）
 *   - 鼠标悬停，显示简短提示
 */

import { useMultiTFFactorScore } from '@domains/strategy';
import { cn } from '@shared/utils/cn';
import { Bell, ChevronDown, ChevronUp, TrendingDown, TrendingUp } from 'lucide-react';
import type React from 'react';
import { useLayoutEffect, useRef, useState } from 'react';

export interface ResonanceBannerProps {
  /** 股票代码 */
  code: string;
  /** 是否启用（默认 true） */
  enabled?: boolean;
  className?: string;
  /** 高度变化回调（V3.1 自然滚动流布局，展开/收起时上报高度） */
  onHeightChange?: (height: number) => void;
}

export const ResonanceBanner: React.FC<ResonanceBannerProps> = ({ code, enabled = true, className, onHeightChange }) => {
  const { resonance, isLoading } = useMultiTFFactorScore(enabled ? code : null);
  const [expanded, setExpanded] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  const hasResonance = !isLoading && resonance && resonance.type;

  // 测量容器高度并上报（展开/收起、数据变化时触发）
  // 不渲染时 ref 为 null，上报 0
  useLayoutEffect(() => {
    if (!onHeightChange) return;
    const el = containerRef.current;
    onHeightChange(el ? el.offsetHeight : 0);
  }, [expanded, hasResonance, onHeightChange]);

  // 加载中或无共振时不显示
  if (!hasResonance) {
    return null;
  }

  const isBuy = resonance.type === 'buy';
  const label = isBuy ? '多周期共振买入' : '多周期共振卖出';
  const Icon = isBuy ? TrendingUp : TrendingDown;

  return (
    <div ref={containerRef} className={cn('shrink-0 border-b border-border', isBuy ? 'bg-orange-500/10' : 'bg-orange-500/10', className)}>
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        className={cn(
          'flex w-full items-center gap-2 px-3 py-1.5 text-left text-xs font-medium',
          'text-orange-400 hover:bg-orange-500/20 transition-colors',
        )}
      >
        <Bell className="h-3.5 w-3.5" />
        <Icon className="h-3.5 w-3.5" />
        <span className="flex-1">{label}（强信号）</span>
        <span className="text-[10px] text-orange-400/70">
          {resonance.strength}/{resonance.details.length} 周期
        </span>
        {expanded ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
      </button>

      {expanded && (
        <div className="border-t border-orange-500/20 bg-deep-space-2/60 px-3 py-2">
          <div className="mb-1 text-[10px] uppercase tracking-wider text-orange-400/70">各周期评分详情</div>
          <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-4">
            {resonance.details.map((d) => (
              <div
                key={d.period}
                className={cn(
                  'flex items-center justify-between rounded border px-2 py-1 text-[11px]',
                  d.score >= 3
                    ? 'border-green-500/30 bg-green-500/10 text-green-400'
                    : d.score <= -3
                      ? 'border-red-500/30 bg-red-500/10 text-red-400'
                      : 'border-border bg-deep-space-1/40 text-muted-foreground',
                )}
              >
                <span className="font-mono">{d.period}</span>
                <span className="font-semibold">
                  {d.score > 0 ? '+' : ''}
                  {d.score.toFixed(1)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default ResonanceBanner;
