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

import { FactorMarkerProvider, useFactorScore } from '@domains/strategy';
import {
  realtimeSubscribeApiV1MarketDataRealtimeSubscribePost,
  realtimeUnsubscribeApiV1MarketDataRealtimeUnsubscribePost,
} from '@infrastructure/api/generated/lianghuaQuantAPI';
import { useDebounce } from '@shared/hooks/useDebounce';
import type { IChartApi } from 'lightweight-charts';
import { AlertCircle, Loader2 } from 'lucide-react';
import type React from 'react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { LoadConfig } from '../config/loadStrategy';
import type { MarkerProvider } from '../engine/core';
import { KLineChartEngine } from '../engine/KLineChartEngine';
import type { CrosshairDataPoint, IndicatorConfigProp, OverlayLine, TradeMarker } from '../engine/types';
import { useHistoryPagination } from '../hooks/useHistoryPagination';
import { useKLineQuery } from '../hooks/useKLineQuery';
import { useRealtimeQuote } from '../hooks/useRealtimeQuote';
import { useViewportExpansion } from '../hooks/useViewportExpansion';
import { KLineSkeleton } from './KLineSkeleton';
import { MarketRegistry } from '../markets/MarketRegistry';
import { realtimeTickAggregator } from '../services';
import type { ChartTypeVariant, KLineDataPoint } from '../types';
import { isIntradayPeriod, type KLinePeriod } from '../types/KLinePeriod';

export interface KLineChartContainerProps {
  /** Stock code, e.g. "SH.600000" or "HK.00700" */
  code: string;
  period: KLinePeriod;
  chartType: ChartTypeVariant;
  /** Pre-fetched trade markers (from portfolio store). Optional. */
  tradeMarkers?: TradeMarker[];
  /** Pre-computed overlay lines (from factor store). Optional. */
  overlayLines?: OverlayLine[];
  /** 指标配置列表（overlay + independent，来自 useKLineDataStore） */
  indicators?: IndicatorConfigProp[];
  /** Display height in px. */
  height?: number;
  /** 主图 pane 固定高度（含成交量）。设置后主图不再自适应拉伸。 */
  mainPaneHeight?: number;
  /** 副图默认高度。设置后所有独立指标副图使用此高度。 */
  subPaneHeight?: number;
  /** Start date (YYYY-MM-DD). Optional. */
  start?: string;
  /** End date (YYYY-MM-DD). Optional. */
  end?: string;
  /** Adjust type. Default 'NONE' (与后端 v2.7 默认对齐). */
  adjust?: 'NONE' | 'QFQ' | 'HFQ';
  /** Return latest N rows (0 = all). */
  count?: number;
  /** Crosshair update callback. */
  onCrosshairUpdate?: (data: CrosshairDataPoint | null) => void;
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
  indicators = [],
  height = 500,
  mainPaneHeight,
  subPaneHeight,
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
  const totalAvailable = query.data?.totalAvailable;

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

  // 追踪上一次的 code 和 period，用于区分股票切换 vs 周期切换
  const prevCodeRef = useRef(code);
  const prevPeriodRef = useRef(period);

  // 初始拉取完成后，**首次**写入 mergedData
  // 注意：必须排除 placeholderData（keepPreviousData 保留的旧数据），否则切股票时旧数据会被写入
  useEffect(() => {
    const rows = query.data?.rows;
    if (rows && rows.length > 0 && initialDataRef.current === null && !query.isPlaceholderData) {
      initialDataRef.current = rows;
      setMergedData(rows);
    }
  }, [query.data?.rows, query.isPlaceholderData]);

  // 历史数据分页加载（抽离自内联逻辑）
  const { loadEarlier, loadLater } = useHistoryPagination({
    code,
    period,
    adjust,
    mergedData,
    expandSize: loadConfig?.expandSize ?? 500,
    onDataMerged: (merged) => setMergedData(merged),
  });

  // 主动加载：当缓存数据接近上限时，提前拉取新数据
  useEffect(() => {
    if (!totalAvailable || !mergedData || mergedData.length === 0) return;
    if (!loadLater) return;

    const remaining = totalAvailable - mergedData.length;
    const threshold = loadConfig?.expandThreshold ?? 100;

    if (remaining < threshold) {
      const latestTime = mergedData[mergedData.length - 1].time_key;
      loadLater(latestTime);
    }
  }, [mergedData?.length, totalAvailable, loadLater, loadConfig?.expandThreshold]);

  // 启用视口扩容（仅 viewport 模式）
  const expansionEnabled = loadConfig?.mode === 'viewport';
  useViewportExpansion({
    chart: chartRef.current,
    data: mergedData,
    mode: loadConfig?.mode ?? 'full',
    expandThreshold: loadConfig?.expandThreshold ?? 100,
    expandSize: loadConfig?.expandSize ?? 500,
    onLoadEarlier: expansionEnabled ? loadEarlier : undefined,
    onLoadLater: expansionEnabled ? loadLater : undefined,
    // 切换股票/周期/复权时重置扩容状态，避免旧周期 throttle 锁影响新周期
    resetKey: `${code}_${period}_${adjust}`,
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

  // 计算最终展示数据：
  // - mergedData 有数据时用 mergedData（分页/扩容后的完整数据）
  // - 切换股票时（placeholderData）保留旧数据展示，避免骨架屏闪烁
  // - 注意：mergedData 作为分页数据源保持精确，仅展示层用旧数据过渡
  const data: KLineDataPoint[] = mergedData.length > 0
    ? mergedData
    : (query.data?.rows ?? []);

  // 是否处于"切换股票中"状态：有旧数据占位但新数据尚未到达
  // 股票切换：code 变化导致的 placeholder
  const isSwitchingSymbol =
    query.isPlaceholderData && mergedData.length === 0 && code !== prevCodeRef.current;

  // 是否处于"切换周期中"状态：period 变化且新数据未到达
  // 周期切换：code 未变但 period 变化导致的 placeholder
  const isSwitchingPeriod =
    query.isPlaceholderData &&
    mergedData.length === 0 &&
    code === prevCodeRef.current &&
    period !== prevPeriodRef.current;

  // 实时行情订阅(v2.1 方式 C)：当前图表 code 通知后端订阅/取消订阅
  // 优化：REST 订阅/取消订阅做 200ms 去抖，快速切换股票时避免反复订阅
  const debouncedCode = useDebounce(code, 200);
  const quotes = useRealtimeQuote([code]);
  useEffect(() => {
    let cancelled = false;
    realtimeSubscribeApiV1MarketDataRealtimeSubscribePost({
      code: debouncedCode,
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
        code: debouncedCode,
        subtypes: ['QUOTE'],
      }).catch(() => {
        // 取消订阅失败可忽略
      });
    };
  }, [debouncedCode]);

  // 切换股票时立即清空因子评分 Provider，避免旧股票数据残留
  useEffect(() => {
    factorProviderRef.current.setScoreHistory([]);
  }, [code]);

  // 更新上一次的 code/period 引用（用于区分切换类型）
  useEffect(() => {
    prevCodeRef.current = code;
    prevPeriodRef.current = period;
  }, [code, period]);

  // 切换股票时立即清空策略信号 Provider（外部注入的），避免旧股票信号残留
  useEffect(() => {
    strategyMarkerProvider?.clearAll?.();
  }, [code, strategyMarkerProvider]);

  // 将最新 tick 合并到最后一根 K 线，驱动 Engine 实时刷新
  // 仅日内分钟线周期启用：日线及以上周期的单根K线跨度大，实时跳动无意义且浪费性能
  const realtimeBar = useMemo(() => {
    if (!isIntradayPeriod(period)) return undefined;
    const tick = quotes[code];
    const lastBar = data[data.length - 1];
    if (!tick || !lastBar) return undefined;
    return realtimeTickAggregator.merge(lastBar, tick);
  }, [quotes, data, code, period]);

  // 仅首次加载（无任何旧数据）时显示骨架屏；切换股票时保留旧图表 + 加载遮罩
  const isInitialLoading = query.isLoading && !query.isPlaceholderData && mergedData.length === 0;
  if (isInitialLoading) {
    return (
      <KLineSkeleton
        style={{ height }}
        message="加载 K 线数据..."
      />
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
    <div className="relative h-full w-full">
      <KLineChartEngine
        data={data}
        chartType={chartType}
        marketId={marketId}
        height={height}
        mainPaneHeight={mainPaneHeight}
        subPaneHeight={subPaneHeight}
        markers={tradeMarkers}
        markerProviders={markerProviders}
        overlayLines={overlayLines}
        indicators={indicators}
        onCrosshairUpdate={onCrosshairUpdate}
        onChartReady={handleChartReady}
        showVolume={showVolume}
        showGrid={showGrid}
        crosshairMagnet={crosshairMagnet}
        realtimeBar={realtimeBar}
        indicatorCacheKey={`${code}_${period}_${adjust}`}
        symbolKey={`${code}_${period}_${adjust}`}
      />
      {isSwitchingSymbol && (
        <div className="pointer-events-none absolute right-2 top-2 z-10 flex items-center gap-1.5 rounded-md bg-deep-space-2/80 px-2 py-1 text-[10px] text-text-secondary backdrop-blur-sm">
          <Loader2 className="h-3 w-3 animate-spin" />
          <span>切换中…</span>
        </div>
      )}
      {isSwitchingPeriod && (
        <div className="pointer-events-none absolute left-0 right-0 top-0 z-10 flex items-center justify-center">
          <div className="flex h-0.5 w-full items-center overflow-hidden bg-deep-space-2/30">
            <div className="h-full w-1/3 animate-[shimmer_1.5s_ease-in-out_infinite] bg-gradient-to-r from-transparent via-primary/60 to-transparent" />
          </div>
        </div>
      )}
    </div>
  );
};

export default KLineChartContainer;
// EOF
