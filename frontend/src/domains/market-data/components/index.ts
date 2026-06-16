/**
 * market-data/components 桶出口
 *
 * 新视觉栈组件（Quant Terminal Pro）：
 *   - WatchlistPanel: 自选股列表（左栏）
 *   - ChartPanel:     K线图面板（中栏，含工具栏 + 摘要 + 图表）
 *   - OrderPanel:     快速交易面板（右栏，玻璃态）
 *
 * V2 兼容组件（v2 架构保留，PeriodSelector / ChartTypeSelector / KLineView 等）：
 *   - PeriodSelector: 周期下拉（MUI Select 风格）
 *   - ChartTypeSelector: 图表类型下拉
 *   - KLineChartContainer: 纯数据容器（V3 已重写，对接后端 v2.7）
 *   - KLineView: 顶层 K 线页面（V2 MUI 风格）
 *   - ComingSoon: 兜底占位
 */

export { ChartPanel } from './ChartPanel';
export { ChartTypeSelector } from './ChartTypeSelector';
export { ComingSoon } from './ComingSoon';
export { KLineChartContainer } from './KLineChartContainer';
export { KLineView } from './KLineView';
export { OrderPanel } from './OrderPanel';
export { PeriodSelector } from './PeriodSelector';
export { WatchlistPanel } from './WatchlistPanel';
