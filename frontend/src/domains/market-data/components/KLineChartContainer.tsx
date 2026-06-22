/**
 * KLineChartContainer - Bridges V2 stores and queries to the pure KLineChartEngine.
 *
 * Responsibilities:
 *   1. Fetch K-line data via useKLineQuery (talks to backend market_data)
 *   2. Resolve market config by stock code prefix (MarketRegistry)
 *   3. Bridge store-derived data (trade markers, indicator overlays) into Engine props
 *   4. 接入因子评分数据流（v3.0 §7）：useFactorScore → FactorMarkerProvider
 *   5. 接入策略信号 overlay：StrategyMarkerProvider
 *   6. 视口驱动扩容（RFC-0003 viewport 模式）：useViewportExpansion
 *   7. Map crosshair updates back to UI state if needed
 *
 * This is the ONLY component that knows about V2 stores. The Engine below
 * is pure rendering — no business coupling.
 */

import { Skeleton } from '@shared/components/ui';
import { useFactorScore } from '@domains/strategy';
import { FactorMarkerProvider } from '@domains/strategy';
import { AlertCircle } from 'lucide-react';
import type { IChartApi } from 'lightweight-charts';
import type React from 'react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { KLineChartEngine } from '../engine/KLineChartEngine';
import type { CrosshairUpdate, OverlayLine, TradeMarker } from '../engine/types';
import type { MarkerProvider } from '../engine/core';
import {
  getKlineApiV1MarketDataKlineGet,
  realtimeSubscribeApiV1MarketDataRealtimeSubscribePost,
  realtimeUnsubscribeApiV1MarketDataRealtimeUnsubscribePost,
} from '@infrastructure/api/generated/lianghuaQuantAPI';
import { useKLineQuery } from '../hooks/useKLineQuery';
import { useRealtimeQuote } from '../hooks/useRealtimeQuote';
import {
  mergeKLineData,
  useViewportExpansion,
} from '../hooks/useViewportExpansion';
import { realtimeTickAggregator } from '../services';
import { MarketRegistry } from '../markets/MarketRegistry';
import type { ChartTypeVariant, KLineDataPoint, KLineResponse } from '../types';
import type { KLinePeriod } from '../types/KLinePeriod';
import type { LoadConfig } from '../config/loadStrategy';

export interface KLineChartContainerProps {
  /** Stock code, e.g. "SH.600000" or "HK.00700" */
  code: string;
  period: KLinePeriod;
  chartType: ChartTypeVariant;
  /** Pre-fetched trade markers (from portfolio store). Optional. */
  tradeMarkers?: TradeMarker[];
  /** Pre-computed overlay lines (from factor store). Optional. */
  overlayLines?: OverlayLine[];
  /** Display height in px. */
  height?: number;
  /** Start date (YYYY-MM-DD). Optional. */
  start?: string;
  /** End date (YYYY-MM-DD). Optional. */
  end?: string;
  /** Adjust type. Default 'NONE' (与后端 v2.7 默认对齐). */
  adjust?: 'NONE' | 'QFQ' | 'HFQ';
  /** Return latest N rows (0 = all). */
  count?: number;
  /** Crosshair update callback. */
  onCrosshairUpdate?: (u: CrosshairUpdate) => void;
  /** 是否显示成交量副图（默认 true） */
  showVolume?: boolean;
  /** 是否显示网格（默认 true） */
  showGrid?: boolean;
  /** 十字光标是否启用 Magnet 模式（默认 true） */
  crosshairMagnet?: boolean;
  /** Loading placeholder. */
  LoadingComponent?: React.ComponentType;
  /** Error placeholder. */
  ErrorComponent?: React.ComponentType<{ error: Error }>;
  /** 是否启用因子评分 markers（默认 true） */
  enableFactorScore?: boolean;
  /** 策略信号 MarkerProvider（可选，由 KLineChartArea 创建并注入） */
  strategyMarkerProvider?: MarkerProvider;
  /** 策略 MarkerProvider 内部信号版本（变化时触发 MarkerManager 刷新） */
  strategyMarkerVersion?: number;
  /** K 线数据加载完成回调（供父组件复用数据，避免重复请求） */
  onDataLoaded?: (rows: KLineDataPoint[]) => void;
  /**
   * 分级加载配置（RFC-0003）。
   * - full 模式：不做视口扩容，一次性全量
   * - viewport 模式：监听 chart 视口，触边时按 expandSize 自动加载更早/更新的数据
   */
  loadConfig?: LoadConfig;
}

export const KLineChartContainer: React.FC<KLineChartContainerProps> = ({
  code,
  period,
  chartType,
  tradeMarkers = [],
  overlayLines = [],
  height = 500,
  start,
  end,
  adjust = 'NONE',
  count = 240,
  onCrosshairUpdate,
  showVolume = true,
  showGrid = true,
  crosshairMagnet = true,
  enableFactorScore = true,
  strategyMarkerProvider,
  strategyMarkerVersion,
  onDataLoaded,
  loadConfig,
}) => {
  // Resolve market config from stock code prefix (e.g. "SH." → ashare)
  const marketId = useMemo(() => {
    const upper = code.toUpperCase();
    for (const m of MarketRegistry.getAll()) {
      if (m.prefixes.some((p) => upper.startsWith(p.toUpperCase()))) {
        return m.id as 'ashare' | 'hkstock' | 'usstock';
      }
    }
    return MarketRegistry.getDefault().id as 'ashare' | 'hkstock' | 'usstock';
  }, [code]);

  const query = useKLineQuery({ code, kline_type: period, start, end, adjust, count });

  // 因子评分数据流（v3.0 §7）：useFactorScore → FactorMarkerProvider
  const factorScoreQuery = useFactorScore(enableFactorScore ? code : null, period);
  const factorProviderRef = useRef<FactorMarkerProvider>(new FactorMarkerProvider());

  // 评分历史变化时更新 Provider
  useEffect(() => {
    const history = factorScoreQuery.data?.score_history ?? [];
    factorProviderRef.current.setScoreHistory(history);
  }, [factorScoreQuery.data]);

  // 收集所有 MarkerProviders
  const markerProviders: MarkerProvider[] = useMemo(() => {
    const providers: MarkerProvider[] = [];
    if (enableFactorScore) {
      providers.push(factorProviderRef.current);
    }
    if (strategyMarkerProvider) {
      providers.push(strategyMarkerProvider);
    }
    return providers;
  }, [enableFactorScore, strategyMarkerProvider, strategyMarkerVersion]);

  // ===== RFC-0003 viewport 模式：合并初始 + 扩容数据 =====
  const [mergedData, setMergedData] = useState<KLineDataPoint[]>([]);
  const chartRef = useRef<IChartApi | null>(null);
  // 记录初始拉取快照（避免后续被 useKLineQuery 的 keepPreviousData 覆盖）
  const initialDataRef = useRef<KLineDataPoint[] | null>(null);

  // 切换股票/周期时重置合并状态
  useEffect(() => {
    setMergedData([]);
    initialDataRef.current = null;
  }, [code, period, adjust, start, end]);

  // 初始拉取完成后，**首次**写入 mergedData
  useEffect(() => {
    const rows = query.data?.rows;
    if (rows && rows.length > 0 && initialDataRef.current === null) {
      initialDataRef.current = rows;
      setMergedData(rows);
    }
  }, [query.data?.rows]);

  // 视口扩容回调：向左加载更早数据
  const handleLoadEarlier = useCallback(
    async (anchorTime: string | number) => {
      try {
        const resp = (await getKlineApiV1MarketDataKlineGet({
          code,
          kline_type: period,
          adjust,
          end: String(anchorTime),
          count: loadConfig?.expandSize ?? 500,
        })) as KLineResponse;
        const rows = resp.rows;
        if (rows.length === 0) return null;
        setMergedData((prev) => mergeKLineData(prev, rows, 'prepend'));
        return rows;
      } catch (e) {
        // eslint-disable-next-line no-console
        console.warn('[KLineChartContainer] loadEarlier failed:', e);
        return null;
      }
    },
    [code, period, adjust, loadConfig?.expandSize],
  );

  // 视口扩容回调：向右加载更新数据
  const handleLoadLater = useCallback(
    async (anchorTime: string | number) => {
      try {
        const resp = (await getKlineApiV1MarketDataKlineGet({
          code,
          kline_type: period,
          adjust,
          start: String(anchorTime),
          count: loadConfig?.expandSize ?? 500,
        })) as KLineResponse;
        const rows = resp.rows;
        if (rows.length === 0) return null;
        setMergedData((prev) => mergeKLineData(prev, rows, 'append'));
        return rows;
      } catch (e) {
        // eslint-disable-next-line no-console
        console.warn('[KLineChartContainer] loadLater failed:', e);
        return null;
      }
    },
    [code, period, adjust, loadConfig?.expandSize],
  );

  // 启用视口扩容（仅 viewport 模式）
  const expansionEnabled = loadConfig?.mode === 'viewport';
  useViewportExpansion({
    chart: chartRef.current,
    data: mergedData,
    mode: loadConfig?.mode ?? 'full',
    expandThreshold: loadConfig?.expandThreshold ?? 100,
    expandSize: loadConfig?.expandSize ?? 500,
    onLoadEarlier: expansionEnabled ? handleLoadEarlier : undefined,
    onLoadLater: expansionEnabled ? handleLoadLater : undefined,
  });

  // chart 实例就绪回调
  const handleChartReady = useCallback((chart: IChartApi) => {
    chartRef.current = chart;
  }, []);

  // 数据加载完成通知父组件
  useEffect(() => {
    if (mergedData.length > 0) {
      onDataLoaded?.(mergedData);
    }
  }, [mergedData, onDataLoaded]);

  // 计算最终的 data：合并数据优先，否则用 query.data
  const data: KLineDataPoint[] = mergedData.length > 0 ? mergedData : (query.data?.rows ?? []);

  // 实时行情订阅(v2.1 方式 C)：当前图表 code 通知后端订阅/取消订阅
  const quotes = useRealtimeQuote([code]);
  useEffect(() => {
    let cancelled = false;
    realtimeSubscribeApiV1MarketDataRealtimeSubscribePost({
      code,
      subtypes: ['QUOTE'],
    }).catch((e: unknown) => {
      if (!cancelled) {
        // eslint-disable-next-line no-console
        console.warn('[KLineChartContainer] realtime subscribe failed:', e);
      }
    });
    return () => {
      cancelled = true;
      realtimeUnsubscribeApiV1MarketDataRealtimeUnsubscribePost({
        code,
        subtypes: ['QUOTE'],
      }).catch(() => {
        // 取消订阅失败可忽略
      });
    };
  }, [code]);

  // 将最新 tick 合并到最后一根 K 线，驱动 Engine 实时刷新
  const realtimeBar = useMemo(() => {
    const tick = quotes[code];
    const lastBar = data[data.length - 1];
    if (!tick || !lastBar) return undefined;
    return realtimeTickAggregator.merge(lastBar, tick);
  }, [quotes, data, code]);

  if (query.isLoading && mergedData.length === 0) {
    return (
      <div className="flex h-full w-full flex-col gap-2 p-3" style={{ height }}>
        <Skeleton className="h-4 w-40" />
        <Skeleton className="h-full w-full" />
      </div>
    );
  }
  if (query.isError) {
    return (
      <div
        className="flex h-full w-full items-center justify-center gap-2 rounded-md border border-destructive/30 bg-destructive/10 text-sm text-destructive"
        style={{ height }}
      >
        <AlertCircle className="h-4 w-4" />
        <span>K线加载失败：{(query.error as Error | null)?.message ?? '未知错误'}</span>
      </div>
    );
  }

  return (
    <KLineChartEngine
      data={data}
      chartType={chartType}
      marketId={marketId}
      height={height}
      markers={tradeMarkers}
      markerProviders={markerProviders}
      overlayLines={overlayLines}
      onCrosshairUpdate={onCrosshairUpdate}
      onChartReady={handleChartReady}
      showVolume={showVolume}
      showGrid={showGrid}
      crosshairMagnet={crosshairMagnet}
      realtimeBar={realtimeBar}
    />
  );
};

export default KLineChartContainer;
// EOF
