/**
 * market-data/components 桶出口
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §3.1
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.2
 *
 * V3 组件（无向后兼容）：
 *   - WatchlistPanel: 自选股列表（LeftSidebar Section 1）
 *   - KLineChartContainer: K 线数据容器（对接 useKLineQuery + useFactorScore）
 *   - KLineChartArea: K 线图表区（CenterPanel KLineWorkspace RIGHT）
 *   - KLineToolbar: K 线工具栏（指标/周期/工具）
 *   - ResonanceBanner: 多周期共振信号横幅（v3.0 §5.2.3）
 *   - FeatureContent: market-data FeatureContent（CenterPanel Section 3）
 *   - SmartContextPanel: market-data SmartContext（RightPanel Section 2）
 *
 * 注：MarkerRenderer 已删除，markers 渲染由 engine/core/MarkerManager + MarkerProvider 模式接管（v3.0 §3.4.2）。
 */

export { DagVisualization } from './DagVisualization';
export { FeatureContent } from './FeatureContent';
export { KLineChartArea } from './KLineChartArea';
export { KLineChartContainer } from './KLineChartContainer';
export { KLineSkeleton } from './KLineSkeleton';
export { KLineToolbar } from './KLineToolbar';
export { ResonanceBanner } from './ResonanceBanner';
export { SmartContextPanel } from './SmartContextPanel';
export { WatchlistPanel } from './WatchlistPanel';
