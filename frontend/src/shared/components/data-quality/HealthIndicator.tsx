/**
 * HealthIndicator — 状态栏健康度指示器
 *
 * Phase 2 状态栏组件，以小型图标 + tooltip 的形式展示整体数据健康度。
 *
 * 显示内容：
 *   - 小型图标 + 分数（如 📊 98）
 *   - hover 时显示详细信息：
 *     - 整体健康度
 *     - K线质量
 *     - 因子质量
 *     - 缓存命中率
 *     - 最后更新时间
 */

import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from '@shared/components/ui';
import { cn } from '@shared/utils/cn';
import { Activity, BarChart3, Database, Sparkles, Clock } from 'lucide-react';
import React, { useMemo } from 'react';
import { getQualityLevel } from './DataQualityBadge';

// ── 类型定义 ──────────────────────────────────────────────

export interface HealthDetail {
  /** K线质量分数（0-100） */
  klineQuality: number;
  /** 因子质量分数（0-100） */
  factorQuality: number;
  /** 缓存命中率（0-100，百分比） */
  cacheHitRate: number;
  /** 最后更新时间戳（毫秒） */
  lastUpdate: number;
}

export interface HealthIndicatorProps {
  /** 整体健康度分数（0-100），不传时由 detail 计算平均值 */
  score?: number;
  /** 详细健康数据 */
  detail?: HealthDetail;
  /** 尺寸：sm 用于状态栏，md 用于更大场景，默认 sm */
  size?: 'sm' | 'md';
  /** 自定义 className */
  className?: string;
}

// ── 颜色映射 ──────────────────────────────────────────────

const LEVEL_COLORS: Record<string, string> = {
  excellent: 'text-quantum-growth',
  good: 'text-yellow-500',
  fair: 'text-orange-500',
  poor: 'text-quantum-loss',
};

// ── 工具函数 ──────────────────────────────────────────────

function formatLastUpdate(timestamp: number): string {
  const now = Date.now();
  const diff = Math.max(0, now - timestamp);
  const seconds = Math.floor(diff / 1000);
  if (seconds < 5) return '刚刚';
  if (seconds < 60) return `${seconds} 秒前`;
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes} 分钟前`;
  const hours = Math.floor(minutes / 60);
  return `${hours} 小时前`;
}

// ── 组件 ──────────────────────────────────────────────

export const HealthIndicator: React.FC<HealthIndicatorProps> = ({
  score,
  detail,
  size = 'sm',
  className,
}) => {
  // 计算整体分数
  const overallScore = useMemo(() => {
    if (score !== undefined) return Math.round(Math.max(0, Math.min(100, score)));
    if (detail) {
      const avg = (detail.klineQuality + detail.factorQuality + detail.cacheHitRate) / 3;
      return Math.round(avg);
    }
    return 100; // 默认满分
  }, [score, detail]);

  const level = getQualityLevel(overallScore);
  const colorClass = LEVEL_COLORS[level] ?? LEVEL_COLORS.excellent;

  const sizeClasses = size === 'sm'
    ? 'h-5 text-[10px]'
    : 'h-6 text-xs';

  return (
    <TooltipProvider>
      <Tooltip>
        <TooltipTrigger asChild>
          <div
            className={cn(
              'inline-flex cursor-pointer items-center gap-1 rounded px-1.5 font-mono transition-colors hover:bg-white/5',
              sizeClasses,
              colorClass,
              className,
            )}
            data-testid="health-indicator"
            data-score={overallScore}
            data-level={level}
          >
            <Activity className={cn(size === 'sm' ? 'h-3 w-3' : 'h-3.5 w-3.5')} />
            <span className="tabular-nums" data-testid="health-indicator-score">
              {overallScore}
            </span>
          </div>
        </TooltipTrigger>
        <TooltipContent
          side="top"
          className="w-56 p-0"
          data-testid="health-tooltip"
        >
          <div className="p-3">
            {/* 整体健康度 */}
            <div className="mb-2 flex items-center justify-between border-b border-border pb-2">
              <span className="text-[10px] text-text-secondary">整体健康度</span>
              <span className={cn('font-mono text-sm font-bold tabular-nums', colorClass)}>
                {overallScore}/100
              </span>
            </div>

            {/* 详细指标 */}
            <div className="space-y-1.5">
              <DetailRow
                icon={<BarChart3 className="h-3 w-3" />}
                label="K线质量"
                value={detail?.klineQuality ?? 0}
                suffix="/100"
              />
              <DetailRow
                icon={<Sparkles className="h-3 w-3" />}
                label="因子质量"
                value={detail?.factorQuality ?? 0}
                suffix="/100"
              />
              <DetailRow
                icon={<Database className="h-3 w-3" />}
                label="缓存命中率"
                value={detail?.cacheHitRate ?? 0}
                suffix="%"
              />
              <div className="mt-2 flex items-center gap-1 border-t border-border pt-2 text-[9px] text-text-tertiary">
                <Clock className="h-2.5 w-2.5" />
                <span>
                  最后更新：{detail ? formatLastUpdate(detail.lastUpdate) : '未知'}
                </span>
              </div>
            </div>
          </div>
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
};

// ── 子组件：详情行 ──────────────────────────────────

interface DetailRowProps {
  icon: React.ReactNode;
  label: string;
  value: number;
  suffix?: string;
}

const DetailRow: React.FC<DetailRowProps> = ({ icon, label, value, suffix = '' }) => {
  const level = getQualityLevel(value);
  const colorClass = LEVEL_COLORS[level] ?? LEVEL_COLORS.excellent;

  return (
    <div className="flex items-center justify-between">
      <div className="flex items-center gap-1.5 text-[10px] text-text-secondary">
        <span className="text-text-tertiary">{icon}</span>
        <span>{label}</span>
      </div>
      <span className={cn('font-mono tabular-nums', colorClass)}>
        {value}{suffix}
      </span>
    </div>
  );
};

export default HealthIndicator;
