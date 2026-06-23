/**
 * shared/components/data-quality 桶出口
 *
 * Phase 2 数据质量相关组件：
 *   - DataQualityBadge: 质量徽章
 *   - HealthIndicator: 状态栏健康度指示器
 */

export { DataQualityBadge, getQualityLabel, getQualityLevel } from './DataQualityBadge';
export type { DataQualityBadgeProps, QualityLevel, QualitySize } from './DataQualityBadge';
export { HealthIndicator } from './HealthIndicator';
export type { HealthDetail, HealthIndicatorProps } from './HealthIndicator';
