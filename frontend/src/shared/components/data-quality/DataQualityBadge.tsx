/**
 * DataQualityBadge — 数据质量徽章
 *
 * Phase 2 数据质量指示器组件，根据分数显示不同颜色的质量徽章：
 *   - 90+  绿色（优秀）
 *   - 70-89 黄色（良好）
 *   - 60-69 橙色（一般）
 *   - < 60 红色（不合格）
 *
 * 支持三种尺寸：sm / md / lg
 * 可选显示文字标签
 */

import { cn } from '@shared/utils/cn';
import { CheckCircle2, AlertTriangle, XCircle } from 'lucide-react';
import type React from 'react';

// ── 类型定义 ──────────────────────────────────────────────

export type QualityLevel = 'excellent' | 'good' | 'fair' | 'poor';
export type QualitySize = 'sm' | 'md' | 'lg';

export interface DataQualityBadgeProps {
  /** 质量分数（0-100） */
  score: number;
  /** 尺寸：sm / md / lg，默认 sm */
  size?: QualitySize;
  /** 是否显示文字标签，默认 false */
  showLabel?: boolean;
  /** 自定义 className */
  className?: string;
}

// ── 工具函数 ──────────────────────────────────────────────

/** 根据分数获取质量等级 */
export function getQualityLevel(score: number): QualityLevel {
  const clamped = Math.max(0, Math.min(100, score));
  if (clamped >= 90) return 'excellent';
  if (clamped >= 70) return 'good';
  if (clamped >= 60) return 'fair';
  return 'poor';
}

/** 获取等级对应的标签文字 */
export function getQualityLabel(level: QualityLevel): string {
  const labels: Record<QualityLevel, string> = {
    excellent: '优秀',
    good: '良好',
    fair: '一般',
    poor: '不合格',
  };
  return labels[level];
}

// ── 样式配置 ──────────────────────────────────────────────

const SIZE_STYLES: Record<QualitySize, { badge: string; icon: string; text: string }> = {
  sm: {
    badge: 'h-5 px-1.5 gap-1 text-[9px]',
    icon: 'h-3 w-3',
    text: 'text-[9px]',
  },
  md: {
    badge: 'h-6 px-2 gap-1.5 text-[10px]',
    icon: 'h-3.5 w-3.5',
    text: 'text-[10px]',
  },
  lg: {
    badge: 'h-7 px-2.5 gap-2 text-xs',
    icon: 'h-4 w-4',
    text: 'text-xs',
  },
};

const LEVEL_STYLES: Record<QualityLevel, { bg: string; text: string; border: string }> = {
  excellent: {
    bg: 'bg-quantum-growth/15',
    text: 'text-quantum-growth',
    border: 'border-quantum-growth/30',
  },
  good: {
    bg: 'bg-yellow-500/15',
    text: 'text-yellow-500',
    border: 'border-yellow-500/30',
  },
  fair: {
    bg: 'bg-orange-500/15',
    text: 'text-orange-500',
    border: 'border-orange-500/30',
  },
  poor: {
    bg: 'bg-quantum-loss/15',
    text: 'text-quantum-loss',
    border: 'border-quantum-loss/30',
  },
};

const LEVEL_ICONS: Record<QualityLevel, React.ReactNode> = {
  excellent: <CheckCircle2 />,
  good: <CheckCircle2 />,
  fair: <AlertTriangle />,
  poor: <XCircle />,
};

// ── 组件 ──────────────────────────────────────────────

export const DataQualityBadge: React.FC<DataQualityBadgeProps> = ({
  score,
  size = 'sm',
  showLabel = false,
  className,
}) => {
  const clampedScore = Math.max(0, Math.min(100, Math.round(score)));
  const level = getQualityLevel(score);
  const sizeStyle = SIZE_STYLES[size];
  const levelStyle = LEVEL_STYLES[level];
  const Icon = LEVEL_ICONS[level];

  return (
    <div
      className={cn(
        'inline-flex items-center rounded-md border font-mono font-medium',
        sizeStyle.badge,
        levelStyle.bg,
        levelStyle.text,
        levelStyle.border,
        className,
      )}
      role="status"
      aria-label={`数据质量：${clampedScore}分，${getQualityLabel(level)}`}
      data-testid="data-quality-badge"
      data-quality-level={level}
      data-score={clampedScore}
    >
      <span className={cn('shrink-0', sizeStyle.icon)}>{Icon}</span>
      <span className="tabular-nums" data-testid="quality-badge-score">
        {clampedScore}
      </span>
      {showLabel && (
        <span className={cn('font-sans', sizeStyle.text)} data-testid="quality-badge-label">
          {getQualityLabel(level)}
        </span>
      )}
    </div>
  );
};

export default DataQualityBadge;
