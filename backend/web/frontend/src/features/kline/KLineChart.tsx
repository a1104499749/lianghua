/**
 * KLineChart — Adapter-driven TradingView Lightweight Charts wrapper.
 *
 * T02 refactored: Removed manual chartType branching, now uses ChartTypeRegistry.
 * Supports all 7 chart types via adapters: candlestick, line, heikin_ashi,
 * hollow_candle, ohlc_bar, area, timeshare.
 *
 * Volume is always embedded inline (HistogramSeries on 'volume' priceScale).
 * Registers with CanvasSyncManager for cross-panel crosshair/time sync.
 *
 * Architecture: Chart is created ONCE on mount (empty deps). Series/data
 * updates run in separate effects that depend on `chartReady` state.
 * This prevents the chart from being destroyed/recreated on every data change.
 */

import React, { useRef, useEffect, useState, useMemo } from 'react';
import Box from '@mui/material/Box';
import {
  createChart,
  HistogramSeries,
  LineSeries,
  type IChartApi,
  type ISeriesApi,
  type SeriesType,
  type HistogramData,
  type LineData,
  type Time,
  CrosshairMode,
  LineStyle,
  ColorType,
} from 'lightweight-charts';
import type { KLineDataPoint, TradeMarker, CrosshairDataPoint } from '@/types/kline';
import { DEFAULT_KLINE_CONFIG } from '@/types/kline';
import { COLORS } from '@/config/constants';
import type { ChartTypeVariant } from '@/types/common';
import { useOptionalChartSyncContext } from '@/contexts/ChartSyncContext';
import { ChartTypeRegistry } from './adapters/ChartTypeRegistry';
import { toLwcTime } from '@/utils/timeFormat';
// Barrel import: triggers all 10 adapter self-registration side-effects
import './adapters';
import type { IndicatorLineSeries } from './useIndicatorCalculation';
import { IndicatorRenderer } from './core/IndicatorRenderer';

/** Lightweight-charts compatible marker format */
interface LWCMarker {
  time: string;
  position: 'aboveBar' | 'belowBar' | 'inBar';
  color: string;
  shape: 'arrowUp' | 'arrowDown' | 'circle';
  text: string;
}

/** Overlay stock data for rendering comparison lines */
export interface OverlayStockRenderData {
  code: string;
  name: string;
  data: LineData<Time>[];
  color: string;
}

interface KLineChartProps {
  data: KLineDataPoint[];
  height?: number | string;
  showVolume?: boolean;
  overlayLines?: IndicatorLineSeries[];
  markers?: TradeMarker[];
  chartType?: ChartTypeVariant;
  chartContainerRef?: React.RefObject<HTMLDivElement>;
  onCrosshairUpdate?: (data: CrosshairDataPoint | null) => void;
  overlayStocks?: OverlayStockRenderData[];
  onChartReady?: (chart: IChartApi) => void;
}

/**
 * Convert TradeMarker[] to lightweight-charts marker format.
 */
function toLightweightMarkers(markers: TradeMarker[]): LWCMarker[] {
  return markers.map((m) => ({
    time: toLwcTime(m.time_key) as string,
    position: m.position,
    color: m.color,
    shape: m.shape,
    text: m.text,
  }));
}

const KLineChart: React.FC<KLineChartProps> = ({
  data,
  height = '100%',
  showVolume = true,
  overlayLines = [],
  markers = [],
  chartType = 'candlestick',
  chartContainerRef,
  onCrosshairUpdate,
  overlayStocks = [],
  onChartReady,
}) => {
  const internalContainerRef = useRef<HTMLDivElement>(null);
  // Prefer external ref only if it's actually attached to a DOM node
  const containerRef = chartContainerRef?.current ? chartContainerRef : internalContainerRef;
  const chartRef = useRef<IChartApi | null>(null);
  /** Generic main series ref (adapter-driven — can be Candlestick/Line/Bar/Area) */
  const mainSeriesRef = useRef<ISeriesApi<SeriesType> | null>(null);
  const volumeSeriesRef = useRef<ISeriesApi<'Histogram'> | null>(null);
  /** Map of overlay line id → series instance */
  const overlaySeriesMapRef = useRef<Map<string, ISeriesApi<'Line'>>>(new Map());
  /** Map of overlay stock code → series instance */
  const overlayStockSeriesMapRef = useRef<Map<string, ISeriesApi<'Line'>>>(new Map());

  // Track whether the chart has been fully initialized (created on mount)
  const [chartReady, setChartReady] = useState(false);

  // ── Stable refs for callbacks ──────────────────────────────────────────
  // These change frequently (every data update) but should NOT trigger
  // chart recreation. We store them in refs and read via .current.
  const onChartReadyRef = useRef(onChartReady);
  onChartReadyRef.current = onChartReady;

  const onCrosshairUpdateRef = useRef(onCrosshairUpdate);
  onCrosshairUpdateRef.current = onCrosshairUpdate;

  const dataRef = useRef(data);
  dataRef.current = data;

  // T02: Get adapter via registry
  const adapter = useMemo(
    () => ChartTypeRegistry.get(chartType),
    [chartType],
  );

  // T02: Transform data via adapter (pure function)
  const transformedData = useMemo(
    () => adapter.transform(data),
    [adapter, data],
  );

  // Ref for transformed data — allows series effect to read latest data
  // without triggering re-runs when data reference changes
  const transformedDataRef = useRef(transformedData);
  transformedDataRef.current = transformedData;

  // Crosshair sync context (optional — null when no provider is mounted)
  const chartSync = useOptionalChartSyncContext();
  const chartSyncRef = useRef(chartSync);
  chartSyncRef.current = chartSync;

  // ── Chart creation (ONE TIME on mount) ──────────────────────────────────
  // This effect has EMPTY deps so the chart is created exactly once.
  // All callbacks that need current data are accessed via refs.
  useEffect(() => {
    if (!containerRef.current) return;

    const container = containerRef.current;
    const chart = createChart(container, {
      width: container.clientWidth,
      height: container.clientHeight || 400,
      layout: {
        background: { type: ColorType.Solid, color: DEFAULT_KLINE_CONFIG.backgroundColor },
        textColor: DEFAULT_KLINE_CONFIG.textColor,
        fontSize: 12,
        fontFamily: "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
      },
      grid: {
        vertLines: { color: DEFAULT_KLINE_CONFIG.gridColor },
        horzLines: { color: DEFAULT_KLINE_CONFIG.gridColor },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: {
          width: 1,
          color: 'rgba(59, 130, 246, 0.4)',
          style: LineStyle.Dashed,
          labelBackgroundColor: COLORS.accentPrimary,
        },
        horzLine: {
          width: 1,
          color: 'rgba(59, 130, 246, 0.4)',
          style: LineStyle.Dashed,
          labelBackgroundColor: COLORS.accentPrimary,
        },
      },
      rightPriceScale: {
        borderColor: COLORS.borderColor,
        scaleMargins: { top: 0.05, bottom: 0.25 },
      },
      timeScale: {
        borderColor: COLORS.borderColor,
        timeVisible: true,
        secondsVisible: false,
      },
    });

    chartRef.current = chart;
    setChartReady(true);

    // Register with CanvasSyncManager
    if (chartSyncRef.current) {
      chartSyncRef.current.registerChart('main', chart, undefined, (time) => {
        const currentData = dataRef.current;
        if (!currentData || currentData.length === 0) return null;
        const timeStr = typeof time === 'number' ? String(time) : time;
        const point = currentData.find((d) => {
          const lwcTime = toLwcTime(d.time_key);
          return String(lwcTime) === timeStr;
        });
        return point ? point.close : null;
      });
    }

    // Handle resize
    const resizeObserver = new ResizeObserver((entries) => {
      const { width, height: h } = entries[0].contentRect;
      chart.applyOptions({ width, height: h });
    });
    resizeObserver.observe(container);

    // Crosshair handler uses refs to always have fresh data/callback
    const handleCrosshairMove = (param: {
      time?: unknown;
      point?: { x: number; y: number };
      seriesData?: Map<unknown, unknown>;
    }): void => {
      if (param.time) {
        const timeStr = typeof param.time === 'string' ? param.time : String(param.time);
        const currentData = dataRef.current;
        if (currentData && currentData.length > 0) {
          // Support both daily (string time_key) and intraday (timestamp time_key)
          const point = currentData.find((d) => {
            const lwcTime = toLwcTime(d.time_key);
            return String(lwcTime) === timeStr;
          });
          if (point) {
            onCrosshairUpdateRef.current?.({
              time_key: point.time_key,
              open: point.open,
              high: point.high,
              low: point.low,
              close: point.close,
              volume: point.volume,
            });
          } else {
            onCrosshairUpdateRef.current?.(null);
          }
        }
      } else {
        onCrosshairUpdateRef.current?.(null);
      }
    };
    chart.subscribeCrosshairMove(handleCrosshairMove);

    // Remove TradingView attribution logo via MutationObserver
    const brandingObserver = new MutationObserver(() => {
      container.querySelectorAll('a[href*="tradingview"]').forEach((el) => el.remove());
      container.querySelectorAll('[class*="attribution"]').forEach((el) => el.remove());
    });
    brandingObserver.observe(container, { childList: true, subtree: true });
    // Initial cleanup for any already-injected elements
    container.querySelectorAll('a[href*="tradingview"]').forEach((el) => el.remove());

    // Notify parent that chart is ready
    onChartReadyRef.current?.(chart);

    return () => {
      resizeObserver.disconnect();
      brandingObserver.disconnect();
      chart.unsubscribeCrosshairMove(handleCrosshairMove);
      if (chartSyncRef.current) {
        chartSyncRef.current.unregisterChart('main');
      }
      chart.remove();
      chartRef.current = null;
      mainSeriesRef.current = null;
      volumeSeriesRef.current = null;
      overlaySeriesMapRef.current.clear();
      overlayStockSeriesMapRef.current.clear();
      setChartReady(false);
    };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []); // EMPTY deps — chart created once on mount

  // ── T02: Adapter-driven main series creation + volume embedding ─────────
  // Depends on chartReady to ensure chart exists before adding series.
  useEffect(() => {
    const chart = chartRef.current;
    const tData = transformedDataRef.current;
    if (!chart || !chartReady || !tData || tData.length === 0) return;

    // Remove existing main series
    if (mainSeriesRef.current) {
      try { chart.removeSeries(mainSeriesRef.current); } catch { /* already removed */ }
      mainSeriesRef.current = null;
    }

    // T02: Create main series via adapter
    try {
      const series = adapter.createSeries(chart, tData);
      mainSeriesRef.current = series;
    } catch (err) {
      console.error(`[KLineChart] Failed to create series for type "${chartType}":`, err);
    }

    // T02: Embed volume inline (always when adapter.showVolume)
    const shouldShowVol = adapter.showVolume && showVolume;
    if (shouldShowVol && !volumeSeriesRef.current) {
      const volSeries = chart.addSeries(HistogramSeries, {
        priceFormat: { type: 'volume' },
        priceScaleId: 'volume',
      });
      chart.priceScale('volume').applyOptions({
        scaleMargins: { top: 0.8, bottom: 0 },
      });
      volumeSeriesRef.current = volSeries;
    } else if (!shouldShowVol && volumeSeriesRef.current) {
      try { chart.removeSeries(volumeSeriesRef.current); } catch { /* already removed */ }
      volumeSeriesRef.current = null;
    }

    chart.timeScale().fitContent();

    // Notify sync manager of the new main series for crosshair sync
    if (mainSeriesRef.current && chartSyncRef.current) {
      chartSyncRef.current.setMainSeries('main', mainSeriesRef.current);
    }
  }, [chartReady, adapter, chartType, showVolume]);

  // ── Update volume data ──────────────────────────────────────────────────
  useEffect(() => {
    if (!volumeSeriesRef.current || !data || data.length === 0) return;

    const volumeData: HistogramData<Time>[] = data.map((d) => ({
      time: toLwcTime(d.time_key) as Time,
      value: d.volume,
      color: d.close >= d.open
        ? DEFAULT_KLINE_CONFIG.volumeUpColor
        : DEFAULT_KLINE_CONFIG.volumeDownColor,
    }));
    volumeSeriesRef.current.setData(volumeData);
  }, [data, chartReady]);

  // ── Update trade markers on main series ─────────────────────────────────
  useEffect(() => {
    const series = mainSeriesRef.current;
    if (!series) return;

    if (!markers || markers.length === 0) {
      if ('setMarkers' in (series as unknown as object)) {
        (series as unknown as { setMarkers: (m: LWCMarker[]) => void }).setMarkers([]);
      }
      return;
    }

    const lwcMarkers = toLightweightMarkers(markers);
    if ('setMarkers' in (series as unknown as object)) {
      (series as unknown as { setMarkers: (m: LWCMarker[]) => void }).setMarkers(lwcMarkers);
    }
  }, [markers, chartReady]);

  // ── Update overlay indicator lines ──────────────────────────────────────
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart || !chartReady) return;
    IndicatorRenderer.renderOverlayLines(chart, overlayLines, overlaySeriesMapRef.current);
  }, [overlayLines, chartReady]);

  // ── Update overlay stock comparison lines ───────────────────────────────
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart || !chartReady) return;

    const seriesMap = overlayStockSeriesMapRef.current;
    const activeCodes = new Set<string>();

    for (const stock of overlayStocks) {
      activeCodes.add(stock.code);
      let series = seriesMap.get(stock.code);
      if (!series) {
        series = chart.addSeries(LineSeries, {
          color: stock.color,
          lineWidth: 1,
          lineStyle: LineStyle.Dashed,
          priceLineVisible: false,
          lastValueVisible: true,
          crosshairMarkerVisible: true,
          priceScaleId: 'overlay',
        });
        seriesMap.set(stock.code, series);
      } else {
        series.applyOptions({ color: stock.color });
      }
      series.setData(stock.data);
    }

    for (const [code, series] of seriesMap) {
      if (!activeCodes.has(code)) {
        try { chart.removeSeries(series); } catch { /* Series may already be removed */ }
        seriesMap.delete(code);
      }
    }

    if (overlayStocks.length > 0 && !seriesMap.has('__scale_initialized')) {
      chart.priceScale('overlay').applyOptions({
        borderColor: COLORS.borderColor,
        scaleMargins: { top: 0.05, bottom: 0.25 },
        visible: true,
      });
      seriesMap.set('__scale_initialized', undefined as unknown as ISeriesApi<'Line'>);
    } else if (overlayStocks.length === 0 && seriesMap.has('__scale_initialized')) {
      try { chart.priceScale('overlay').applyOptions({ visible: false }); } catch { /* scale may not exist */ }
      seriesMap.delete('__scale_initialized');
    }
  }, [overlayStocks, chartReady]);

  return (
    <Box
      ref={internalContainerRef}
      className="kline-chart-container"
      sx={{
        width: '100%',
        height,
        minHeight: 300,
        bgcolor: COLORS.bgSecondary,
        position: 'relative',
        // Hide TradingView attribution logo (CSS backup for MutationObserver)
        '& a[href*="tradingview"]': { display: 'none !important', visibility: 'hidden !important' },
        '& div[id*="tradingview"]': { display: 'none !important' },
        '& .tv-lightweight-charts-attribution': { display: 'none !important' },
        '& [class*="attribution"]': { display: 'none !important' },
      }}
    />
  );
};

export default KLineChart;
