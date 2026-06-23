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

export { useAdaptiveKLineCount } from './useAdaptiveKLineCount';
export type { UseHistoryPaginationParams, UseHistoryPaginationResult } from './useHistoryPagination';
export { useHistoryPagination } from './useHistoryPagination';
export { useKLinePrefetchQueue } from './useKLinePrefetchQueue';
export { useKLineQuery } from './useKLineQuery';
export {
  parseSnapshotRow,
  type QuoteSnapshot,
  useMarketDataSnapshot,
} from './useMarketDataSnapshot';
export { useTieredKLineFetch } from './useTieredKLineFetch';
export type {
  UseViewportExpansionParams,
  UseViewportExpansionResult,
} from './useViewportExpansion';
export {
  extractBoundaryTimes,
  mergeKLineData,
  useViewportExpansion,
} from './useViewportExpansion';
