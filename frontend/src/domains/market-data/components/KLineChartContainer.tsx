/**
 * KLineChartContainer - Bridges V2 stores and queries to the pure KLineChartEngine.
 *
 * Responsibilities:
 *   1. Fetch K-line data via useKLineQuery (talks to backend market_data)
 *   2. Resolve market config by stock code prefix (MarketRegistry)
 *   3. Bridge store-derived data (trade markers, indicator overlays) into Engine props
 *   4. 接入因子评分数据流（v3.0 §7）：useFactorScore → FactorMarkerProvider
 *   5. 接入策略信号 overlay：StrategyMarkerProvider
 *   6. Map crosshair updates back to UI state if needed
 *
 * This is the ONLY component that knows about V2 stores. The Engine below
 * is pure rendering — no business coupling.
 */

import { Skeleton } from '@shared/components/ui';
import { useFactorScore } from '@domains/strategy';
import { FactorMarkerProvider } from '@domains/strategy';
import { AlertCircle } from 'lucide-react';
import type React from 'react';
import { useEffect, useMemo, useRef } from 'react';
import { KLineChartEngine } from '../engine/KLineChartEngine';
import type { CrosshairUpdate, OverlayLine, TradeMarker } from '../engine/types';
import type { MarkerProvider } from '../engine/core';
import { useKLineQuery } from '../hooks/useKLineQuery';
import { MarketRegistry } from '../markets/MarketRegistry';
import type { ChartTypeVariant, KLineDataPoint } from '../types';
import type { KLinePeriod } from '../types/KLinePeriod';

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

  const data: KLineDataPoint[] = query.data?.rows ?? [];

  useEffect(() => {
    if (data.length > 0) {
      onDataLoaded?.(data);
    }
  }, [data, onDataLoaded]);

  if (query.isLoading) {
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
        <span>K线加载失败：{query.error?.message ?? '未知错误'}</span>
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
      showVolume={showVolume}
      showGrid={showGrid}
      crosshairMagnet={crosshairMagnet}
    />
  );
};

export default KLineChartContainer;
