/**
 * useKLineMarkers — K 线 markers BFF 聚合查询 hook
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §6.2
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.4 方案 A
 *
 * 特性：
 *   - 调用后端 BFF 聚合接口（单一 HTTP 请求）
 *   - 根据 useKLineLayoutStore.markerFilters 自动决定请求哪些来源
 *   - 5 秒轮询刷新
 *   - 当所有来源都被筛选掉时禁用查询
 */

import { aggregateKLineMarkers } from '@infrastructure/bff/klineMarkers';
import { queryKeys } from '@infrastructure/cache/queryKeys';
import { useKLineLayoutStore } from '@shared/store/useKLineLayoutStore';
import type { KLineMarker, MarkerSource } from '@shared/types/kline';
import { useQuery } from '@tanstack/react-query';
import { useMemo } from 'react';

export interface UseKLineMarkersOptions {
  /** 时间范围（默认 1Y） */
  timeRange?: '1M' | '3M' | '6M' | '1Y' | '3Y' | 'ALL';
  /** 是否启用轮询（默认 true） */
  refetch?: boolean;
  /** 轮询间隔（默认 5000ms） */
  refetchInterval?: number;
}

export interface UseKLineMarkersResult {
  /** 聚合后的 markers */
  markers: KLineMarker[];
  /** 各来源的 marker 数量 */
  countsBySource: Partial<Record<MarkerSource, number>>;
  /** 加载状态 */
  isLoading: boolean;
  /** 错误 */
  error: Error | null;
  /** 是否正在获取 */
  isFetching: boolean;
  /** 手动刷新 */
  refetch: () => void;
}

/**
 * 获取 K 线 markers（BFF 聚合）
 *
 * @param symbol 股票代码
 * @param options 查询选项
 */
export function useKLineMarkers(symbol: string, options: UseKLineMarkersOptions = {}): UseKLineMarkersResult {
  const { timeRange = '1Y', refetch = true, refetchInterval = 5000 } = options;
  const markerFilters = useKLineLayoutStore((s) => s.markerFilters);

  // 根据筛选状态决定请求哪些来源
  const sources = useMemo<MarkerSource[]>(() => {
    return (Object.keys(markerFilters) as MarkerSource[]).filter((source) => markerFilters[source]);
  }, [markerFilters]);

  const query = useQuery({
    queryKey: queryKeys.kline.markers(symbol, sources),
    queryFn: () => aggregateKLineMarkers({ symbol, sources, timeRange }),
    staleTime: 0,
    refetchInterval: refetch ? refetchInterval : false,
    enabled: sources.length > 0 && !!symbol,
    // 修复交易记录叠加错误：切换股票时立即清除旧 markers，避免显示前一只股票的交易记录
    placeholderData: [],
  });

  const markers = query.data ?? [];

  const countsBySource = useMemo(() => {
    const counts: Partial<Record<MarkerSource, number>> = {};
    for (const m of markers) {
      counts[m.source] = (counts[m.source] ?? 0) + 1;
    }
    return counts;
  }, [markers]);

  return {
    markers,
    countsBySource,
    isLoading: query.isLoading,
    error: query.error,
    isFetching: query.isFetching,
    refetch: query.refetch,
  };
}
