/**
 * engine/core 桶出口 — LWC v5 渲染内核各 Manager
 *
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §3.4.1
 *
 * 所有 Manager 暴露 attach/detach/update 接口，
 * KLineChartEngine 只负责实例化和协调，不含业务逻辑。
 */
export { ChartCore } from './ChartCore';
export type { ChartCoreOptions } from './ChartCore';
export { CrosshairManager } from './CrosshairManager';
export type { CrosshairHandler } from './CrosshairManager';
export { MainSeriesManager } from './MainSeriesManager';
export { MarkerManager, toLwcMarker } from './MarkerManager';
export type { MarkerProvider, RawMarker } from './MarkerManager';
export { OverlayManager } from './OverlayManager';
export type { OverlayLineData } from './OverlayManager';
export { TradeMarkerProvider, tradeMarkerToLwc } from './TradeMarkerProvider';
export { VolumeManager } from './VolumeManager';
export type { VolumeColors } from './VolumeManager';
