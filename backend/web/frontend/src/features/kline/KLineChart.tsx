/**
 * KLineChart — Single-chart multi-pane architecture (LWC v5 native panes).
 *
 * Replaces the old multi-chart + CanvasSyncManager architecture with
 * LWC v5's native single-chart multi-pane support.
 *
 * Architecture:
 * - Single createChart() instance
 * - Pane 0: Main chart (candlestick + overlay indicators + volume)
 * - Pane 1+: Independent indicator panes (MACD, RSI, etc.)
 * - Native crosshair/timeScale sync across all panes
 *
 * @packageDocumentation
 */

import React, { useRef, useEffect, useState, useMemo, useCallback } from 'react';
import Box from '@mui/material/Box';
import {
  createChart,
  HistogramSeries,
  LineSeries,
  CandlestickSeries,
  type IChartApi,
  type ISeriesApi,
  type SeriesType,
  type HistogramData,
  type LineData,
  type Time,
  type MouseEventParams,
  CrosshairMode,
  LineStyle,
  ColorType,
  type SeriesDefinition,
  type DeepPartial,
} from 'lightweight-charts';
import type { KLineDataPoint, TradeMarker, CrosshairDataPoint, CrosshairIndicatorValue } from '@/types/kline';
import { DEFAULT_KLINE_CONFIG } from '@/types/kline';
import { COLORS } from '@/config/constants';
import type { ChartTypeVariant } from '@/types/common';
import { ChartTypeRegistry } from './adapters/ChartTypeRegistry';
import { toLwcTime } from '@/utils/timeFormat';
// Barrel import: triggers all 10 adapter self-registration side-effects
import './adapters';
import type { IndicatorLineSeries } from './useIndicatorCalculation';
import type { IndependentIndicatorResult } from './useIndicatorCalculation';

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
  /** Independent indicator results — each gets its own pane */
  independentResults?: IndependentIndicatorResult[];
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

/**
 * Extract indicator values from param.seriesData Map.
 * This is the KEY function that replaces CanvasSyncManager's price resolution.
 */
function extractIndicatorValues(
  seriesData: Map<ISeriesApi<SeriesType>, unknown>,
  seriesIdToLabel: Map<string, { label: string; color: string }>,
): CrosshairIndicatorValue[] {
  const values: CrosshairIndicatorValue[] = [];
  
  seriesData.forEach((dataPoint, series) => {
    // Skip if we don't have a label for this series
    const seriesAny = series as unknown as { __seriesId?: string };
    const seriesId = seriesAny.__seriesId;
    if (!seriesId || !seriesIdToLabel.has(seriesId)) return;
    
    const { label, color } = seriesIdToLabel.get(seriesId)!;
    
    // Extract value from dataPoint
    if (dataPoint && typeof dataPoint === 'object') {
      const dp = dataPoint as Record<string, unknown>;
      if ('value' in dp && typeof dp.value === 'number') {
        // For independent indicators (seriesId like "MACD::DIF"), prefix with indicator name
        // For overlay indicators (seriesId like "MA5"), use label as-is
        const displayLabel = seriesId.includes('::')
          ? seriesId.split('::')[0] + '-' + label
          : label;
        values.push({ label: displayLabel, value: dp.value, color });
      } else if ('close' in dp && typeof dp.close === 'number') {
        // Candlestick data — not an indicator value, skip
      }
    }
  });
  
  return values;
}

/** Height constants for pane layout */
const MAIN_PANE_HEIGHT = 420; // px — main K-line chart height
const SUB_PANE_HEIGHT = 140;  // px — each independent indicator pane height
const MAX_SUB_PANES = 6;      // max independent indicator panes to prevent canvas overflow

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
  independentResults = [],
}) => {
  const internalContainerRef = useRef<HTMLDivElement>(null);
  const containerRef = chartContainerRef?.current ? chartContainerRef : internalContainerRef;
  const chartRef = useRef<IChartApi | null>(null);
  
  // Series refs
  const mainSeriesRef = useRef<ISeriesApi<SeriesType> | null>(null);
  const volumeSeriesRef = useRef<ISeriesApi<'Histogram'> | null>(null);
  const overlaySeriesMapRef = useRef<Map<string, ISeriesApi<'Line'>>>(new Map());
  const overlayStockSeriesMapRef = useRef<Map<string, ISeriesApi<'Line'>>>(new Map());
  
  // Pane management: indicatorId → paneIndex
  const paneIndexMapRef = useRef<Map<string, number>>(new Map());
  // Series management: seriesId → series instance (with __seriesId attached)
  const indicatorSeriesMapRef = useRef<Map<string, ISeriesApi<SeriesType>>>(new Map());
  // Series ID to label/color mapping (for crosshair data extraction)
  const seriesIdToLabelRef = useRef<Map<string, { label: string; color: string }>>(new Map());
  
  const [chartReady, setChartReady] = useState(false);
  const prevChartTypeRef = useRef(chartType);
  
  // Stable refs for callbacks
  const onChartReadyRef = useRef(onChartReady);
  onChartReadyRef.current = onChartReady;
  
  const onCrosshairUpdateRef = useRef(onCrosshairUpdate);
  onCrosshairUpdateRef.current = onCrosshairUpdate;
  
  const dataRef = useRef(data);
  dataRef.current = data;
  
  const overlayLinesRef = useRef(overlayLines);
  overlayLinesRef.current = overlayLines;
  
  const independentResultsRef = useRef(independentResults);
  independentResultsRef.current = independentResults;
  
  const visibleRangeRef = useRef<{ high: number; low: number } | undefined>(undefined);
  
  // T02: Get adapter via registry
  const adapter = useMemo(
    () => ChartTypeRegistry.get(chartType),
    [chartType],
  );
  
  // T02: Transform data via adapter
  const transformedData = useMemo(
    () => adapter.transform(data),
    [adapter, data],
  );
  
  const transformedDataRef = useRef(transformedData);
  transformedDataRef.current = transformedData;
  
  // ── Chart creation (ONE TIME on mount) ──────────────────────────────────
  useEffect(() => {
    if (!containerRef.current) return;
    
    const container = containerRef.current;
    // Dynamic height based on independent indicator count
    const paneCount = Math.max(0, independentResultsRef.current.length);
    const initialHeight = MAIN_PANE_HEIGHT + paneCount * SUB_PANE_HEIGHT;
    
    const chart = createChart(container, {
      width: container.clientWidth,
      height: initialHeight,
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
      // Enable pane resize handles (v5 feature)
      layout: {
        background: { type: ColorType.Solid, color: DEFAULT_KLINE_CONFIG.backgroundColor },
        textColor: DEFAULT_KLINE_CONFIG.textColor,
        fontSize: 12,
        fontFamily: "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
        panes: {
          enableResize: true,
        },
      },
    });
    
    chartRef.current = chart;
    setChartReady(true);
    
    // Handle resize — only width changes, height is content-driven
    const resizeObserver = new ResizeObserver((entries) => {
      const { width } = entries[0].contentRect;
      const currentPaneCount = Math.max(0, independentResultsRef.current.length);
      const currentHeight = MAIN_PANE_HEIGHT + currentPaneCount * SUB_PANE_HEIGHT;
      chart.applyOptions({ width, height: currentHeight });
    });
    resizeObserver.observe(container);
    
    // Crosshair handler — uses param.seriesData to get ALL pane data
    const handleCrosshairMove = (param: MouseEventParams<Time>): void => {
      if (param.time) {
        // Extract OHLCV from main series (candlestick)
        const candleData = param.seriesData.get(mainSeriesRef.current as ISeriesApi<SeriesType>);
        
        if (candleData && typeof candleData === 'object' && 'close' in candleData) {
          const cd = candleData as { open: number; high: number; low: number; close: number; volume?: number };
          
          // Extract indicator values from seriesData Map
          const indicators = extractIndicatorValues(
            param.seriesData,
            seriesIdToLabelRef.current,
          );
          
          onCrosshairUpdateRef.current?.({
            time_key: param.time as unknown as string, // time is string|number
            open: cd.open,
            high: cd.high,
            low: cd.low,
            close: cd.close,
            volume: cd.volume ?? 0,
            indicators: indicators.length > 0 ? indicators : undefined,
            visibleRange: visibleRangeRef.current,
          });
        } else {
          onCrosshairUpdateRef.current?.(null);
        }
      } else {
        onCrosshairUpdateRef.current?.(null);
      }
    };
    chart.subscribeCrosshairMove(handleCrosshairMove);
    
    // Subscribe to visible range changes
    const handleVisibleRangeChange = (): void => {
      const logicalRange = chart.timeScale().getVisibleLogicalRange();
      if (!logicalRange) return;
      const currentData = dataRef.current;
      if (!currentData || currentData.length === 0) return;
      
      const fromIndex = Math.max(0, Math.floor(logicalRange.from));
      const toIndex = Math.min(currentData.length - 1, Math.ceil(logicalRange.to));
      if (fromIndex > toIndex) return;
      
      let high = -Infinity;
      let low = Infinity;
      for (let i = fromIndex; i <= toIndex; i++) {
        const d = currentData[i];
        if (d) {
          high = Math.max(high, d.high);
          low = Math.min(low, d.low);
        }
      }
      if (high !== -Infinity && low !== Infinity) {
        visibleRangeRef.current = { high, low };
      }
    };
    chart.timeScale().subscribeVisibleLogicalRangeChange(handleVisibleRangeChange);
    
    // Note: TradingView attribution is hidden via CSS in the sx prop below
    // Do NOT use MutationObserver to remove DOM elements directly,
    // as this causes NotFoundError when LWC tries to remove them internally.
    
    // Notify parent
    onChartReadyRef.current?.(chart);
    
    return () => {
      resizeObserver.disconnect();
      chart.unsubscribeCrosshairMove(handleCrosshairMove);
      chart.timeScale().unsubscribeVisibleLogicalRangeChange(handleVisibleRangeChange);
      chart.remove();
      chartRef.current = null;
      mainSeriesRef.current = null;
      volumeSeriesRef.current = null;
      overlaySeriesMapRef.current.clear();
      overlayStockSeriesMapRef.current.clear();
      paneIndexMapRef.current.clear();
      indicatorSeriesMapRef.current.clear();
      seriesIdToLabelRef.current.clear();
      setChartReady(false);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  
  // ── Main series creation/update (pane 0) ──────────────────────────────
  useEffect(() => {
    const chart = chartRef.current;
    const tData = transformedDataRef.current;
    if (!chart || !chartReady || !tData || tData.length === 0) return;
    
    const isTypeChanged = prevChartTypeRef.current !== chartType;
    prevChartTypeRef.current = chartType;
    
    if (mainSeriesRef.current && !isTypeChanged && adapter.updateSeries) {
      try {
        adapter.updateSeries(mainSeriesRef.current, tData);
      } catch (err) {
        console.error(`[KLineChart] Failed to update series data:`, err);
      }
    } else {
      if (mainSeriesRef.current) {
        try { chart.removeSeries(mainSeriesRef.current); } catch { /* already removed */ }
        mainSeriesRef.current = null;
      }
      
      try {
        const series = adapter.createSeries(chart, tData);
        mainSeriesRef.current = series;
      } catch (err) {
        console.error(`[KLineChart] Failed to create series for type "${chartType}":`, err);
      }
    }
    
    // Set pane 0 stretch factor so main chart gets MAIN_PANE_HEIGHT worth of space
    // (relative to sub-panes which have stretch factor 1.0)
    const pane0 = chart.panes()[0];
    if (pane0) {
      pane0.setStretchFactor(MAIN_PANE_HEIGHT / SUB_PANE_HEIGHT);
    }
    
    // Volume series (pane 0, priceScaleId: 'volume')
    const shouldShowVol = adapter.showVolume && showVolume;
    if (shouldShowVol && !volumeSeriesRef.current) {
      const volSeries = chart.addSeries(HistogramSeries, {
        priceFormat: { type: 'volume' },
        priceScaleId: 'volume',
      }, 0); // paneIndex = 0
      chart.priceScale('volume').applyOptions({
        scaleMargins: { top: 0.8, bottom: 0 },
      });
      volumeSeriesRef.current = volSeries;
    } else if (!shouldShowVol && volumeSeriesRef.current) {
      try { chart.removeSeries(volumeSeriesRef.current); } catch { /* already removed */ }
      volumeSeriesRef.current = null;
    }
    
    if (isTypeChanged) {
      chart.timeScale().fitContent();
    }
  }, [chartReady, adapter, chartType, showVolume, transformedData]);
  
  // ── Volume data update ────────────────────────────────────────────────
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
  
  // ── Trade markers update ───────────────────────────────────────────────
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
  
  // ── Overlay indicator lines (pane 0) ─────────────────────────────────
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart || !chartReady) return;
    
    const seriesMap = overlaySeriesMapRef.current;
    const activeIds = new Set<string>();
    
    for (const line of overlayLines) {
      activeIds.add(line.id);
      let series = seriesMap.get(line.id);
      
      if (!series) {
        series = chart.addSeries(LineSeries, {
          color: line.color,
          lineWidth: 1,
          priceLineVisible: false,
          lastValueVisible: true,
          crosshairMarkerVisible: true,
        }, 0); // paneIndex = 0
        
        // Attach seriesId for crosshair data extraction
        (series as unknown as { __seriesId: string }).__seriesId = line.id;
        seriesMap.set(line.id, series);
        seriesIdToLabelRef.current.set(line.id, { label: line.label, color: line.color });
      } else {
        series.applyOptions({ color: line.color });
      }
      
      const lineData: LineData<Time>[] = line.data.map((p) => ({
        time: toLwcTime(p.time_key) as Time,
        value: p.value,
      }));
      series.setData(lineData);
    }
    
    // Remove series that are no longer active
    for (const [id, series] of seriesMap) {
      if (!activeIds.has(id)) {
        try { chart.removeSeries(series); } catch { /* already removed */ }
        seriesMap.delete(id);
        seriesIdToLabelRef.current.delete(id);
      }
    }
  }, [overlayLines, chartReady]);
  
  // ── Overlay stock comparison lines (pane 0) ──────────────────────────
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
        }, 0); // paneIndex = 0
        seriesMap.set(stock.code, series);
      } else {
        series.applyOptions({ color: stock.color });
      }
      
      series.setData(stock.data);
    }
    
    for (const [code, series] of seriesMap) {
      if (!activeCodes.has(code)) {
        try { chart.removeSeries(series); } catch { /* already removed */ }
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
  
  // ── Independent indicator panes (pane 1+) ────────────────────────────
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart || !chartReady) {
      console.log('[KLineChart] independentResults useEffect: chart or chartReady not ready, skipping');
      return;
    }
    
    const currentResults = independentResultsRef.current;
    const paneMap = paneIndexMapRef.current;
    const seriesMap = indicatorSeriesMapRef.current;
    
    console.log('[KLineChart] independentResults useEffect triggered', {
      currentResultsCount: currentResults.length,
      currentResultsIds: currentResults.map(r => r.id),
      paneMapKeys: Array.from(paneMap.keys()),
      chartPanesCount: chart.panes().length,
    });
    
    // Determine if we need to rebuild panes
    // (if the set of indicator IDs has changed)
    const activeIds = new Set(currentResults.map((r) => r.id));
    const existingIds = new Set(paneMap.keys());
    const needsRebuild = 
      activeIds.size !== existingIds.size ||
      ![...activeIds].every((id) => existingIds.has(id));
    
    console.log('[KLineChart] needsRebuild check', {
      activeIds: Array.from(activeIds),
      existingIds: Array.from(existingIds),
      needsRebuild,
    });
    
    if (needsRebuild) {
      // Rebuild: remove all extra panes (keep pane 0), then re-create
      const paneCount = chart.panes().length;
      // Remove panes from last to first (to avoid index shifting)
      for (let i = paneCount - 1; i >= 1; i--) {
        try { chart.removePane(i); } catch (e) {
          console.warn('[KLineChart] removePane failed:', e);
        }
      }
      // Clear all state
      paneMap.clear();
      seriesMap.clear();
      seriesIdToLabelRef.current.clear();
      
      // Limit number of sub-panes to prevent canvas overflow
      const resultsToRender = currentResults.slice(0, MAX_SUB_PANES);
      if (currentResults.length > MAX_SUB_PANES) {
        console.warn(`[KLineChart] Too many independent indicators (${currentResults.length}), showing first ${MAX_SUB_PANES}`);
      }
      
      // Create panes for each indicator
      console.log('[KLineChart] Rebuilding panes, results:', resultsToRender.map(r => r.id));
      for (const result of resultsToRender) {
        try {
          console.log('[KLineChart] Creating pane for', result.id);
          const pane = chart.addPane();
          const paneIndex = chart.panes().length - 1;
          console.log('[KLineChart] Pane created, index:', paneIndex, 'total panes:', chart.panes().length);
          paneMap.set(result.id, paneIndex);
          // Sub-pane stretch factor = 1.0 (base unit), main pane = MAIN/SUB ratio
          pane.setStretchFactor(1.0);
          
          // Add histogram series (if any)
          if (result.histogram) {
            const histSeries = chart.addSeries(
              HistogramSeries,
              {
                priceFormat: { type: 'price', precision: 2, minMove: 0.01 },
                priceLineVisible: false,
                lastValueVisible: false,
              },
              paneIndex,
            );
            const histData = result.histogram.data.map((p) => ({
              time: toLwcTime(p.time_key) as Time,
              value: p.value,
              color: p.value >= 0 ? 'rgba(59, 130, 246, 0.6)' : 'rgba(239, 68, 68, 0.6)',
            }));
            histSeries.setData(histData);
            
            const seriesId = `${result.id}::histogram`;
            (histSeries as unknown as { __seriesId: string }).__seriesId = seriesId;
            seriesMap.set(seriesId, histSeries);
            seriesIdToLabelRef.current.set(seriesId, {
              label: result.histogram.label || result.id,
              color: result.histogram.color || '#3B82F6',
            });
          }
          
          // Add line series
          for (const line of result.series) {
            const lineSeries = chart.addSeries(
              LineSeries,
              {
                color: line.color,
                lineWidth: 1,
                priceLineVisible: false,
                lastValueVisible: false,
                crosshairMarkerVisible: true,
              },
              paneIndex,
            );
            const lineData = line.data.map((p) => ({
              time: toLwcTime(p.time_key) as Time,
              value: p.value,
            }));
            lineSeries.setData(lineData);
            
            const seriesId = `${result.id}::${line.id}`;
            (lineSeries as unknown as { __seriesId: string }).__seriesId = seriesId;
            seriesMap.set(seriesId, lineSeries);
            seriesIdToLabelRef.current.set(seriesId, { label: line.label, color: line.color });
          }
        } catch (e) {
          console.error(`[KLineChart] Failed to create pane for ${result.id}:`, e);
        }
      }
      
      // Update chart height to fit all panes
      const totalPaneCount = chart.panes().length;
      const newHeight = MAIN_PANE_HEIGHT + (totalPaneCount - 1) * SUB_PANE_HEIGHT;
      chart.applyOptions({ height: newHeight });
    } else {
      // No rebuild needed — just update data for existing panes
      for (const result of currentResults) {
        try {
          const paneIndex = paneMap.get(result.id);
          if (paneIndex === undefined) continue;
          
          // Update histogram
          if (result.histogram) {
            const seriesId = `${result.id}::histogram`;
            const histSeries = seriesMap.get(seriesId);
            if (histSeries) {
              const histData = result.histogram.data.map((p) => ({
                time: toLwcTime(p.time_key) as Time,
                value: p.value,
                color: p.value >= 0 ? 'rgba(59, 130, 246, 0.6)' : 'rgba(239, 68, 68, 0.6)',
              }));
              histSeries.setData(histData);
            }
          }
          
          // Update lines
          for (const line of result.series) {
            const seriesId = `${result.id}::${line.id}`;
            const lineSeries = seriesMap.get(seriesId);
            if (lineSeries) {
              const lineData = line.data.map((p) => ({
                time: toLwcTime(p.time_key) as Time,
                value: p.value,
              }));
              lineSeries.setData(lineData);
            }
          }
        } catch (e) {
          console.error(`[KLineChart] Failed to update data for ${result.id}:`, e);
        }
      }
    }
  }, [independentResults, chartReady]);
  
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
        '& a[href*="tradingview"]': { display: 'none !important', visibility: 'hidden !important' },
        '& div[id*="tradingview"]': { display: 'none !important' },
        '& .tv-lightweight-charts-attribution': { display: 'none !important' },
        '& [class*="attribution"]': { display: 'none !important' },
      }}
    />
  );
};

export default KLineChart;
