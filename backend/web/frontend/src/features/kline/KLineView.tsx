/**
 * KLineView — Main K-line view container.
 *
 * v5 refactored: Removed ChartSyncProvider (no longer needed).
 * Independent indicators are now rendered as panes inside KLineChart.
 *
 * TODO: T03 指标交互增强 / T04 回测信号+画线工具
 */

import React, { useState, useMemo, useCallback, useRef, useEffect } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import { useQueryClient } from '@tanstack/react-query';
import type { LineData, Time, IChartApi } from 'lightweight-charts';
import { COLORS, OVERLAY_COLOR_PALETTE } from '@/config/constants';
import { useStockStore } from '@/stores/useStockStore';
import { useNoteStore } from '@/stores/useNoteStore';
import {
  useApiKlineApiKlineCodeGet,
  useFetchSingleStockApiFetchStockPost,
  apiKlineApiKlineCodeGet,
  fetchSingleStockApiFetchStockPost,
} from '@/api/generated';
import { useTradeMarkers } from '@/features/trades/hooks/useTrades';
import { useEventMarkers, useSignalAlertListener } from '@/features/event/hooks/useEventMarkers';
import KLineChart from './KLineChart';
import type { OverlayStockRenderData } from './KLineChart';
import KLineToolbar from './KLineToolbar';
import PeriodSelector from './PeriodSelector';
import OHLCVBar from './components/OHLCVBar';
import CrosshairTooltip from './components/CrosshairTooltip';
import type { CrosshairTooltipHandle } from './components/CrosshairTooltip';
import ChartTypeSelector from './components/ChartTypeSelector';
import { useIndicatorCalculation } from './useIndicatorCalculation';
import { useEventStore } from '@/stores/useEventStore';
import { useRiskStore } from '@/stores/useRiskStore';
import { useEventTraceDialog } from '@/features/event/components/useEventTraceDialog';
import { MarketRegistry } from './markets/MarketRegistry';
import type { KLineDataPoint, OHLCVSnapshot, CrosshairDataPoint, TradeMarker, OverlayStockState } from '@/types/kline';
import type { ChartTypeVariant } from '@/types/common';
import type { Note } from '@/types/note';
import { ErrorBoundary } from '@/components/common/ErrorBoundary';
import { toLwcTime } from '@/utils/timeFormat';
import { noteStorage } from '@/lib/storage/noteStorage';

/** Compute OHLCVSnapshot from the latest K-line data point */
function computeSnapshot(data: KLineDataPoint[]): OHLCVSnapshot | null {
  if (!data || data.length === 0) return null;
  const latest = data[data.length - 1];
  const prev = data.length >= 2 ? data[data.length - 2] : undefined;
  const change: number = prev ? latest.close - prev.close : 0;
  const changePercent: number = prev && prev.close !== 0
    ? ((latest.close - prev.close) / prev.close) * 100
    : 0;
  return {
    open: latest.open, high: latest.high, low: latest.low, close: latest.close,
    prevClose: prev?.close, change, changePercent, volume: latest.volume,
  };
}

/** Normalize K-line data to LineData for overlay stock rendering */
function toLineData(kline: KLineDataPoint[]): LineData<Time>[] {
  return kline.map((d) => ({ time: toLwcTime(d.time_key) as Time, value: d.close }));
}

async function fetchOverlayStockRenderData(
  code: string, name: string, color: string, period: string,
): Promise<OverlayStockRenderData | null> {
  try {
    // 函数式调用 orval 生成的 query 函数（非 hook 场景）
    const resp = await apiKlineApiKlineCodeGet(code, { type: period as never });
    const data = (resp as unknown as { data?: KLineDataPoint[] })?.data ?? [];
    if (!data || data.length === 0) return null;
    return { code, name, color, data: toLineData(data) };
  } catch {
    console.warn(`[KLineView] Failed to fetch overlay stock data for ${code}`);
    return null;
  }
}

export default function KLineView() {
  const {
    currentStock,
    currentPeriod,
    setCurrentPeriod,
    chartType,
    setChartType,
    overlayStocks,
    addOverlayStock,
    removeOverlayStock,
  } = useStockStore();

  const chartInstanceRef = useRef<IChartApi | null>(null);

  // Imperative tooltip ref — updates DOM directly, no React re-renders
  const tooltipRef = useRef<CrosshairTooltipHandle>(null);

  const [noteMarkers, setNoteMarkers] = useState<TradeMarker[]>([]);
  const notes = useNoteStore((s) => s.notes);

  // Crosshair data for updating OHLCVBar in real-time on hover
  const [crosshairData, setCrosshairData] = useState<CrosshairDataPoint | null>(null);

  // Fetch trade markers for current stock
  const { data: tradeMarkersData } = useTradeMarkers(currentStock);
  const tradeMarkers: TradeMarker[] = (tradeMarkersData?.markers ?? []).map((m) => ({
    time_key: m.time,
    position: m.position as 'aboveBar' | 'belowBar' | 'inBar',
    color: m.color,
    shape: m.shape as 'arrowUp' | 'arrowDown' | 'circle' | 'square',
    text: m.text,
  }));

  // ── 因子系统：事件 markers 自动加载 + WebSocket 监听 ──
  const {
    markers: eventMarkers,
    events: factorEvents,
    focusedEvent,
    focusEvent,
    toggleOverlay,
    overlayEnabled,
  } = useEventMarkers();
  useSignalAlertListener();

  // 事件追溯弹窗（全局实例）
  const { renderDialog, open: traceOpen } = useEventTraceDialog({
    onLocateKLine: (timeKey) => {
      // 简单实现：刷新 K线图（实际可通过 chart api 滚动）
      console.log('[KLineView] locate to KLine:', timeKey);
    },
  });

  // 订阅风险事件 markers（止损/止盈/仓位超限/回撤等）
  // 通过 store 订阅确保 UI 跟随状态变化而重渲染
  const riskMarkers = useRiskStore((s) => s.riskMarkers);

  // 转换 eventMarkers 为 TradeMarker 格式以复用 KLineChart 的 setMarkers
  const eventMarkerForChart: TradeMarker[] = useMemo(
    () =>
      eventMarkers.map((m) => ({
        time_key: m.time,
        position: m.position,
        color: m.color,
        shape: m.shape,
        text: m.text,
      })),
    [eventMarkers],
  );

  // Load notes that should appear on chart (show_on_chart=true AND have time_key)
  useEffect(() => {
    if (!currentStock) {
      setNoteMarkers([]);
      return;
    }
    const stockNotes = noteStorage.getNotes(currentStock);
    const markers: TradeMarker[] = stockNotes
      .filter((note: Note) => note.show_on_chart !== false && note.time_key)
      .map((note) => ({
        time_key: note.time_key!,
        position: (note.chart_marker?.position ?? 'aboveBar') as TradeMarker['position'],
        color: note.chart_marker?.color ?? '#9333ea', // purple default
        shape: (note.chart_marker?.shape ?? 'circle') as TradeMarker['shape'],
        text: note.title,
      }));
    setNoteMarkers(markers);
  }, [currentStock, notes]);

  // Overlay stock render data
  const [overlayRenderDataVersion, setOverlayRenderDataVersion] = useState(0);
  const fetchingRef = useRef<Set<string>>(new Set());
  const overlayRenderDataRef = useRef<Map<string, OverlayStockRenderData>>(new Map());

  // T02: Resolve market config from current stock code
  const marketConfig = useMemo(
    () => currentStock ? MarketRegistry.resolve(currentStock) : MarketRegistry.getDefault(),
    [currentStock],
  );

  // Fetch K-line data (orval hook 直接消费)
  const {
    data: klineData,
    isLoading,
    error,
    refetch: refetchKLine,
  } = useApiKlineApiKlineCodeGet(
    currentStock ?? '',
    { type: currentPeriod },
    {
      query: {
        enabled: !!currentStock,
        staleTime: 60_000,
        select: (resp: unknown) => {
          // 后端返回 {type, data: [...], source}；取内层 data 数组
          const r = resp as { data?: KLineDataPoint[] };
          return r?.data ?? [];
        },
      },
    },
  );

  // Auto-fetch from Futu when no data available in DB
  const autoFetchRef = React.useRef(false);
  // Reset auto-fetch guard and crosshair data when stock/period changes
  React.useEffect(() => {
    autoFetchRef.current = false;
    setCrosshairData(null);
  }, [currentStock, currentPeriod]);

  const fetchStockMut = useFetchSingleStockApiFetchStockPost();

  React.useEffect(() => {
    if (!currentStock || autoFetchRef.current) return;
    if (!isLoading && klineData !== undefined && klineData.length === 0) {
      autoFetchRef.current = true;
      const stockToFetch = currentStock;
      console.warn(`[KLine] ${stockToFetch}: No data in DB, fetching current period first...`);

      // Phase 1: Only fetch the currently selected period (fast — ~1-2s)
      fetchStockMut.mutateAsync({ data: { code: stockToFetch, kline_types: [currentPeriod] } })
        .then(() => {
          console.log(`[KLine] ${stockToFetch}: Current period fetched, refetching chart...`);
          refetchKLine();
        })
        .catch((err: unknown) => {
          console.error(`[KLine] ${stockToFetch}: Fetch error - ${err}`);
        })
        .finally(() => {
          autoFetchRef.current = false;
          // Phase 2: Background-fetch remaining periods (non-blocking)
          console.log(`[KLine] ${stockToFetch}: Background-fetching remaining periods...`);
          fetchStockMut.mutateAsync({ data: { code: stockToFetch } }).catch(() => {});
        });
    }
  }, [currentStock, isLoading, klineData, refetchKLine, currentPeriod, fetchStockMut]);

  const { overlayLines, independentResults } = useIndicatorCalculation(klineData || []);
  const snapshot = useMemo<OHLCVSnapshot | null>(() => computeSnapshot(klineData || []), [klineData]);

  // Fetch overlay stock data
  React.useEffect(() => {
    const fetchMissingOverlayData = async (): Promise<void> => {
      const currentMap = new Map(overlayRenderDataRef.current);
      let changed = false;
      for (const stock of overlayStocks) {
        if (!stock.visible) continue;
        if (currentMap.has(stock.code) || fetchingRef.current.has(stock.code)) continue;
        fetchingRef.current.add(stock.code);
        const renderData = await fetchOverlayStockRenderData(stock.code, stock.name, stock.color, currentPeriod);
        fetchingRef.current.delete(stock.code);
        if (renderData) { currentMap.set(stock.code, renderData); changed = true; }
      }
      const activeCodes = new Set(overlayStocks.filter((s) => s.visible).map((s) => s.code));
      for (const code of currentMap.keys()) {
        if (!activeCodes.has(code)) { currentMap.delete(code); changed = true; }
      }
      if (changed) {
        overlayRenderDataRef.current = currentMap;
        setOverlayRenderDataVersion((v) => v + 1);
      }
    };
    fetchMissingOverlayData().catch(console.warn);
  }, [overlayStocks, currentPeriod]);

  const overlayStockDataArray = useMemo<OverlayStockRenderData[]>(() => {
    void overlayRenderDataVersion;
    return Array.from(overlayRenderDataRef.current.values());
  }, [overlayRenderDataVersion]);

  // Crosshair update — updates tooltip DOM imperatively + OHLCVBar via state
  const handleCrosshairUpdate = useCallback((data: CrosshairDataPoint | null): void => {
    tooltipRef.current?.update(data);
    setCrosshairData(data);
  }, []);

  const handleChartTypeChange = useCallback((type: ChartTypeVariant): void => {
    setChartType(type);
  }, [setChartType]);

  const handleAddOverlay = useCallback((code: string): void => {
    const trimmed = code.trim();
    if (!trimmed) return;
    if (overlayStocks.some((s) => s.code === trimmed)) return;
    const colorIndex = overlayStocks.length % OVERLAY_COLOR_PALETTE.length;
    const newStock: OverlayStockState = {
      code: trimmed, name: trimmed, color: OVERLAY_COLOR_PALETTE[colorIndex],
      mode: 'absolute', visible: true,
    };
    addOverlayStock(newStock);
  }, [overlayStocks, addOverlayStock]);

  const handleRemoveOverlayStock = useCallback((code: string): void => {
    removeOverlayStock(code);
    overlayRenderDataRef.current.delete(code);
    setOverlayRenderDataVersion((v) => v + 1);
  }, [removeOverlayStock]);

  const handleChartReady = useCallback((chart: IChartApi): void => {
    chartInstanceRef.current = chart;
  }, []);

  const handleResetZoom = useCallback((): void => {
    const chart = chartInstanceRef.current;
    if (chart) chart.timeScale().fitContent();
  }, []);

  // ── Viewport auto-download: fetch more data when user scrolls to left edge ──
  const queryClient = useQueryClient();
  const viewportFetchingRef = useRef(false);
  const handleViewportNeedMoreData = useCallback((earliestTime: string) => {
    if (!currentStock || viewportFetchingRef.current) return;
    // Only auto-download for daily and longer periods (minute data is too heavy for auto-fetch)
    const MINUTE_PERIODS = new Set(['1m', '3m', '5m', '10m', '15m', '30m', '60m', '120m']);
    if (MINUTE_PERIODS.has(currentPeriod)) return;

    viewportFetchingRef.current = true;
    // Calculate new start date: go back 1 year from the earliest data point
    const earliest = new Date(earliestTime);
    const newStart = new Date(earliest);
    newStart.setFullYear(newStart.getFullYear() - 1);
    const startStr = newStart.toISOString().slice(0, 10);
    // End date: just before the earliest data point
    const endBeforeEarliest = new Date(earliest);
    endBeforeEarliest.setDate(endBeforeEarliest.getDate() - 1);
    const endStr = endBeforeEarliest.toISOString().slice(0, 10);

    console.log(`[KLine] Viewport auto-download: fetching ${currentStock} ${currentPeriod} from ${startStr} to ${endStr}`);
    // 函数式调用 orval 生成的 mutation 函数（非 hook 场景，参数直接传 body）
    fetchSingleStockApiFetchStockPost({
      code: currentStock,
      kline_types: [currentPeriod],
      start: startStr,
      end: endStr,
    })
      .then((result: unknown) => {
        if (result) {
          console.log(`[KLine] Viewport auto-download complete, refreshing chart...`);
          queryClient.invalidateQueries({ queryKey: ['kline', currentStock, currentPeriod] });
        }
      })
      .catch((err: unknown) => {
        console.warn(`[KLine] Viewport auto-download failed:`, err);
      })
      .finally(() => {
        viewportFetchingRef.current = false;
      });
  }, [currentStock, currentPeriod, queryClient]);

  // Auto-fit chart when stock or period changes (new data loaded)
  useEffect(() => {
    const chart = chartInstanceRef.current;
    if (chart && klineData && klineData.length > 0) {
      // Small delay to ensure series data is set
      const timer = setTimeout(() => {
        chart.timeScale().fitContent();
      }, 50);
      return () => clearTimeout(timer);
    }
  }, [currentStock, currentPeriod, klineData]);

  return (
    <Box sx={{ flexShrink: 0, display: 'flex', flexDirection: 'column', p: 2 }}>
      {/* Chart header */}
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5 }}>
          <Typography variant="h4" sx={{ fontSize: 18, fontWeight: 600 }}>
            {currentStock}
          </Typography>
          <Box sx={{ px: 1, py: 0.4, bgcolor: COLORS.bgCard, borderRadius: 0.5, fontSize: 12, fontFamily: 'monospace', color: COLORS.textMuted }}>
            {currentPeriod}
          </Box>
          {overlayLines.length > 0 && (
            <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
              {overlayLines.map((line) => {
                const currentValue = crosshairData?.indicators?.find(i => i.label === line.label)?.value;
                return (
                  <Box key={line.id} sx={{ px: 0.75, py: 0.2, bgcolor: `${line.color}20`, border: `1px solid ${line.color}40`, borderRadius: 0.5, fontSize: 10, color: line.color, fontWeight: 600, fontFamily: 'monospace' }}>
                    {line.label}: {currentValue !== undefined ? currentValue.toFixed(2) : '--'}
                  </Box>
                );
              })}
            </Box>
          )}
          {overlayStocks.filter((s) => s.visible).length > 0 && (
            <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
              {overlayStocks.filter((s) => s.visible).map((stock) => (
                <Box key={stock.code} onClick={() => handleRemoveOverlayStock(stock.code)}
                  sx={{ px: 0.75, py: 0.2, bgcolor: `${stock.color}20`, border: `1px solid ${stock.color}60`, borderRadius: 0.5, fontSize: 10, color: stock.color, fontWeight: 600, fontFamily: 'monospace', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 0.5,
                    '&:hover': { bgcolor: `${stock.color}40`, '& .remove-icon': { opacity: 1 } },
                  }}>
                  <span>{stock.name}</span>
                  <span className="remove-icon" style={{ opacity: 0.6, fontSize: 11, lineHeight: 1, marginLeft: 2 }}>✕</span>
                </Box>
              ))}
            </Box>
          )}
        </Box>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5 }}>
          <ChartTypeSelector value={chartType} onChange={handleChartTypeChange} supportsTimeShare={marketConfig.supportsTimeShare} />
          <KLineToolbar onAddOverlay={handleAddOverlay} onResetZoom={handleResetZoom} />
        </Box>
      </Box>

      {/* Period selector */}
      <PeriodSelector currentPeriod={currentPeriod} onPeriodChange={setCurrentPeriod} />

      {/* OHLCV data bar — shows crosshair data on hover, snapshot otherwise */}
      <Box sx={{ mb: 1 }}>
        <OHLCVBar snapshot={snapshot} crosshairData={crosshairData} />
      </Box>

      {/* Chart area — single KLineChart with multiple panes, scrollable */}
      <Box sx={{ flexShrink: 0, display: 'flex', flexDirection: 'column', overflow: 'auto', maxHeight: 'calc(100vh - 280px)' }}>
        {isLoading ? (
          <Box sx={{ height: 400, display: 'flex', alignItems: 'center', justifyContent: 'center', color: COLORS.textMuted, bgcolor: COLORS.bgSecondary, borderRadius: 1 }}>
            加载K线数据中...
          </Box>
        ) : error ? (
          <Box sx={{ height: 400, display: 'flex', alignItems: 'center', justifyContent: 'center', color: COLORS.colorUp, bgcolor: COLORS.bgSecondary, borderRadius: 1 }}>
            加载失败: {(error as Error).message}
          </Box>
        ) : (
          <ErrorBoundary
            fallback={
              <Box sx={{
                height: 400,
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
                bgcolor: COLORS.bgSecondary,
                borderRadius: 1,
                gap: 1,
              }}>
                <Typography sx={{ color: COLORS.colorUp, fontSize: 14 }}>K线图表加载异常</Typography>
                <Typography sx={{ color: COLORS.textMuted, fontSize: 12 }}>请检查数据或刷新页面</Typography>
              </Box>
            }
          >
            <Box sx={{ display: 'flex', flexDirection: 'column' }}>
              {/* Main chart + indicator panes — all in one chart */}
              <Box sx={{ flexShrink: 0, position: 'relative' }}>
                <KLineChart
                  key={independentResults.map(r => r.id).join(',')}
                  data={klineData || []}
                  overlayLines={overlayLines}
                  markers={[...tradeMarkers, ...noteMarkers, ...eventMarkerForChart]}
                  riskMarkers={riskMarkers}
                  chartType={chartType}
                  onCrosshairUpdate={handleCrosshairUpdate}
                  overlayStocks={overlayStockDataArray}
                  onChartReady={handleChartReady}
                  independentResults={independentResults}
                  onViewportNeedMoreData={handleViewportNeedMoreData}
                />

                <CrosshairTooltip ref={tooltipRef} />
                {renderDialog()}
              </Box>
            </Box>
          </ErrorBoundary>
        )}
      </Box>

      {/* Data info bar */}
      <Box sx={{ display: 'flex', gap: 3, py: 1.25, fontSize: 12, color: COLORS.textMuted }}>
        <span>数据: {klineData?.length ?? 0} 条</span>
        <span>来源: Futu OpenAPI</span>
        <span>市场: {marketConfig.name}</span>
        {overlayLines.length > 0 && <span>叠加指标: {overlayLines.length} 条线</span>}
        {independentResults.length > 0 && <span>子图: {independentResults.length} 个</span>}
        {overlayStocks.length > 0 && <span>叠加股票: {overlayStocks.length} 个</span>}
        <span>更新: {new Date().toLocaleString('zh-CN')}</span>
      </Box>
    </Box>
  );
}
