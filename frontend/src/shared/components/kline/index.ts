/**
 * shared/components/kline 桶出口 — K 线外壳组件（8 领域共用）
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §3.1
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.2
 *
 * 这些组件是纯 UI 外壳，不依赖任何领域业务。
 * 业务组件（KLineChartArea/MarkerRenderer 等）在 domains/market-data/components/。
 */

export { KLineCollapseBar, type KLineCollapseBarProps } from './KLineCollapseBar';
export { KLineSection, type KLineSectionProps } from './KLineSection';
export { KLineWorkspace, type KLineWorkspaceProps } from './KLineWorkspace';
export { MarkerLegend, type MarkerLegendProps } from './MarkerLegend';
export { MarketInsight, type MarketInsightProps } from './MarketInsight';
