/**
 * MarkerRenderer — markers 渲染器
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §8.3
 *
 * 职责：
 *   - 从 useKLineMarkers 获取 BFF 聚合 markers
 *   - 根据 useKLineLayoutStore.markerFilters 过滤
 *   - 当 markers > 1000 时启用聚类
 *   - 转换为 Lightweight Charts 格式并设置到 series
 *
 * 纯逻辑组件，无 UI（返回 null）。
 */

import { useKLineMarkers } from '@shared/hooks/useKLineMarkers';
import { useKLineLayoutStore } from '@shared/store/useKLineLayoutStore';
import type { KLineMarker } from '@shared/types/kline';
import { clusterMarkers } from '@shared/utils/markerClustering';
import type { ISeriesApi, SeriesMarker, Time } from 'lightweight-charts';
import { useEffect, useMemo } from 'react';

export interface MarkerRendererProps {
  /** 主图 series（Candlestick 或其他） */
  series: ISeriesApi<'Candlestick'>;
  /** 股票代码 */
  symbol: string;
}

export const MarkerRenderer = ({ series, symbol }: MarkerRendererProps) => {
  const markerFilters = useKLineLayoutStore((s) => s.markerFilters);
  const { markers, isLoading } = useKLineMarkers(symbol);

  // 根据筛选状态过滤 markers
  const filteredMarkers = useMemo<KLineMarker[]>(() => {
    if (!markers) return [];
    return markers.filter((m) => markerFilters[m.source]);
  }, [markers, markerFilters]);

  // markers 聚类（>1000 时启用）
  const clusteredMarkers = useMemo<KLineMarker[]>(() => {
    if (filteredMarkers.length > 1000) {
      return clusterMarkers(filteredMarkers);
    }
    return filteredMarkers;
  }, [filteredMarkers]);

  // 转换为 Lightweight Charts 格式并设置
  useEffect(() => {
    const lwcMarkers: SeriesMarker<Time>[] = clusteredMarkers.map((m) => ({
      time: m.time as Time,
      position: m.position,
      color: m.color,
      shape: m.shape,
      text: m.text,
    }));

    // 使用类型断言绕过 lightweight-charts v5 的类型限制
    (series as unknown as { setMarkers: (markers: SeriesMarker<Time>[]) => void }).setMarkers(lwcMarkers);
  }, [series, clusteredMarkers]);

  // 加载状态（仅用于调试，不影响渲染）
  if (isLoading && clusteredMarkers.length === 0) {
    return null;
  }

  return null;
};

export default MarkerRenderer;
