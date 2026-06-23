/**
 * market-data/hooks 桶出口
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §3.1
 *
 * V3 hooks（无向后兼容）：
 *   - useKLineQuery: K 线数据 React Query hook
 *   - useTieredKLineFetch: 分层异步预取（日线立即返回 + 分钟后台拉取）
 *   - useViewportExpansion: 视口驱动扩容（RFC-0003 viewport 模式）
 */
export { useKLineQuery } from './useKLineQuery';
export { useTieredKLineFetch } from './useTieredKLineFetch';
export {
  useViewportExpansion,
  mergeKLineData,
  extractBoundaryTimes,
} from './useViewportExpansion';
export type {
  UseViewportExpansionParams,
  UseViewportExpansionResult,
} from './useViewportExpansion';
export {
  useMarketDataSnapshot,
  parseSnapshotRow,
  type QuoteSnapshot,
} from './useMarketDataSnapshot';
export { useKLinePrefetchQueue } from './useKLinePrefetchQueue';
export { useAdaptiveKLineCount } from './useAdaptiveKLineCount';
