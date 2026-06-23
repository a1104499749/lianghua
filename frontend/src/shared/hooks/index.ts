/**
 * shared/hooks 桶出口
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §3.1
 *
 * V3 hooks（无向后兼容）：
 *   - useApiQuery / useApiMutation: 通用 API 查询/变更 hooks
 *   - useDebounce: 防抖 hook
 *   - useLocalStorage: localStorage 持久化 hook
 *   - useWebSocket: WebSocket 连接 hook
 *   - useKLineMarkers: K 线 markers BFF 聚合查询 hook
 */

export { useApiMutation, useApiQuery } from './useApi';
export { useDebounce } from './useDebounce';
export {
  markAssetReady,
  markAssetStale,
  reportQualityIssue,
  updateLoadingProgress,
  useDataEventSync,
} from './useDataEventSync';
export {
  computeOverallStatus,
  loadingStateBus,
  useDataLoading,
  useMultiDataLoading,
} from './useDataLoading';
export { useKLineMarkers } from './useKLineMarkers';
export { useLocalStorage } from './useLocalStorage';
export { useWebSocket } from './useWebSocket';
