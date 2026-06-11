/**
 * SubChart — Renders independent indicators below the main K-line chart.
 *
 * T02 refactored: Removed built-in PanelSeparator (now standalone).
 * Added CanvasSyncManager registration for cross-panel sync.
 * No longer renders volume (embedded in main chart).
 *
 * T04: Refactored IndicatorSubPanel — separate chart lifecycle from data updates.
 * Chart is created once on mount, data updates only call setData().
 * TODO: T05 指标交互增强 / T06 画线工具
 */

import React, { useRef, useEffect } from 'react';
import Box from '@mui/material/Box';
import {
  createChart,
  LineSeries,
  HistogramSeries,
  type IChartApi,
  type ISeriesApi,
  type SeriesType,
  type LineData,
  type HistogramData,
  type Time,
  CrosshairMode,
  LineStyle,
  ColorType,
} from 'lightweight-charts';
import { COLORS } from '@/config/constants';
import { useIndicatorStore } from '@/stores/useIndicatorStore';
import { useOptionalChartSyncContext } from '@/contexts/ChartSyncContext';
import type { IndependentIndicatorResult } from './useIndicatorCalculation';
import { DEFAULT_KLINE_CONFIG } from '@/types/kline';
import { toLwcTime } from '@/utils/timeFormat';

interface SubChartProps {
  results: IndependentIndicatorResult[];
  timeRange?: { from: Time; to: Time };
}

const DEFAULT_HEIGHTS: Record<string, number> = {
  MACD: 120, RSI: 100, KDJ: 100, ATR: 100, OBV: 100,
  WR: 100, CCI: 100, DMI: 100, BIAS: 100, TRIX: 100, DMA: 100, ROC: 100,
};
const FALLBACK_HEIGHT = 100;
const MIN_HEIGHT = 60;

function getDefaultHeight(id: string): number {
  return DEFAULT_HEIGHTS[id] ?? FALLBACK_HEIGHT;
}

function getHistogramColor(value: number): string {
  return value >= 0 ? 'rgba(59, 130, 246, 0.6)' : 'rgba(239, 68, 68, 0.6)';
}

/** T04: Individual indicator panel — registers with CanvasSyncManager */
const IndicatorSubPanel: React.FC<{
  result: IndependentIndicatorResult;
  height: number;
  panelId: string;
}> = ({ result, height, panelId }) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<Map<string, ISeriesApi<'Line' | 'Histogram'>>>(new Map());
  
  // T04: CanvasSyncManager context (optional — safe when not wrapped)
  const chartSync = useOptionalChartSyncContext();
  
  const resizeObserverRef = useRef<ResizeObserver | null>(null);
  const brandingObserverRef = useRef<MutationObserver | null>(null);

  // Effect 1: Create chart (on mount, panelId change)
  // Chart is created once and reused across data updates
  useEffect(() => {
    if (!containerRef.current) return;

    const container = containerRef.current;
    const chart = createChart(container, {
      width: container.clientWidth,
      height,
      layout: {
        background: { type: ColorType.Solid, color: DEFAULT_KLINE_CONFIG.backgroundColor },
        textColor: DEFAULT_KLINE_CONFIG.textColor,
        fontSize: 10,
        fontFamily: "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
      },
      grid: {
        vertLines: { color: DEFAULT_KLINE_CONFIG.gridColor },
        horzLines: { color: DEFAULT_KLINE_CONFIG.gridColor },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { width: 1, color: 'rgba(59, 130, 246, 0.3)', style: LineStyle.Dashed, labelBackgroundColor: COLORS.accentPrimary },
        horzLine: { width: 1, color: 'rgba(59, 130, 246, 0.3)', style: LineStyle.Dashed, labelBackgroundColor: COLORS.accentPrimary },
      },
      rightPriceScale: { borderColor: COLORS.borderColor, scaleMargins: { top: 0.1, bottom: 0.1 } },
      timeScale: { borderColor: COLORS.borderColor, timeVisible: true, secondsVisible: false, visible: false },
      // Disable independent interaction — sub-charts follow main chart only
      handleScroll: false,
      handleScale: false,
    });

    chartRef.current = chart;

    // T04: Register with CanvasSyncManager
    if (chartSync) {
      chartSync.registerChart(panelId, chart);
    }

    // Remove TradingView branding
    const brandingObserver = new MutationObserver(() => {
      container.querySelectorAll('a[href*="tradingview"]').forEach((el) => el.remove());
      container.querySelectorAll('[class*="attribution"]').forEach((el) => el.remove());
    });
    brandingObserver.observe(container, { childList: true, subtree: true });
    // Initial cleanup for any already-injected elements
    container.querySelectorAll('a[href*="tradingview"]').forEach((el) => el.remove());
    brandingObserverRef.current = brandingObserver;

    // Sync sub-chart's visible range to main chart's range
    if (chartSync?.canvasSyncManager) {
      const mainRange = chartSync.canvasSyncManager.getVisibleLogicalRange('main');
      if (mainRange) {
        chart.timeScale().setVisibleLogicalRange(mainRange);
      }
    }

    const resizeObserver = new ResizeObserver((entries) => {
      const { width } = entries[0].contentRect;
      chart.applyOptions({ width });
    });
    resizeObserver.observe(container);
    resizeObserverRef.current = resizeObserver;

    return () => {
      if (resizeObserverRef.current) {
        resizeObserverRef.current.disconnect();
      }
      if (brandingObserverRef.current) {
        brandingObserverRef.current.disconnect();
      }
      if (chartSync) chartSync.unregisterChart(panelId);
      chart.remove();
      chartRef.current = null;
      seriesRef.current.clear();
    };
  }, [panelId]); // eslint-disable-line react-hooks/exhaustive-deps

  // Effect 2: Update data (when result changes)
  // Reuses existing chart and series, only calls setData()
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;

    // Update histogram series
    if (result.histogram) {
      let histSeries = seriesRef.current.get(result.histogram.id);
      if (!histSeries) {
        // Create histogram series if it doesn't exist
        const histData: HistogramData<Time>[] = result.histogram.data.map((p) => ({
          time: toLwcTime(p.time_key) as Time,
          value: p.value,
          color: getHistogramColor(p.value),
        }));
        histSeries = chart.addSeries(HistogramSeries, {
          priceFormat: { type: 'price', precision: 2, minMove: 0.01 },
          priceLineVisible: false,
          lastValueVisible: false,
        }) as ISeriesApi<'Histogram'>;
        histSeries.setData(histData);
        seriesRef.current.set(result.histogram.id, histSeries);
      } else {
        // Update existing histogram series data
        const histData: HistogramData<Time>[] = result.histogram.data.map((p) => ({
          time: toLwcTime(p.time_key) as Time,
          value: p.value,
          color: getHistogramColor(p.value),
        }));
        histSeries.setData(histData);
      }
    }

    // Update line series
    for (const line of result.series) {
      let lineSeries = seriesRef.current.get(line.id);
      if (!lineSeries) {
        // Create line series if it doesn't exist
        const lineData: LineData<Time>[] = line.data.map((p) => ({
          time: toLwcTime(p.time_key) as Time,
          value: p.value,
        }));
        lineSeries = chart.addSeries(LineSeries, {
          color: line.color,
          lineWidth: 1,
          priceLineVisible: false,
          lastValueVisible: false,
          crosshairMarkerVisible: true,
        }) as ISeriesApi<'Line'>;
        lineSeries.setData(lineData);
        seriesRef.current.set(line.id, lineSeries);
      } else {
        // Update existing line series data
        const lineData: LineData<Time>[] = line.data.map((p) => ({
          time: toLwcTime(p.time_key) as Time,
          value: p.value,
        }));
        lineSeries.setData(lineData);
      }
    }

    // Remove series that are no longer in result
    const activeIds = new Set<string>();
    if (result.histogram) activeIds.add(result.histogram.id);
    for (const line of result.series) activeIds.add(line.id);
    
    for (const [id, series] of seriesRef.current) {
      if (!activeIds.has(id)) {
        try { chart.removeSeries(series); } catch { /* already removed */ }
        seriesRef.current.delete(id);
      }
    }

    // Notify sync manager of the first series for crosshair sync
    if (chartSync && seriesRef.current.size > 0) {
      const firstSeries = seriesRef.current.values().next().value;
      if (firstSeries) {
        chartSync.setMainSeries(panelId, firstSeries as ISeriesApi<SeriesType>);
      }
    }

    // T04: Register price resolver for crosshair sync
    if (chartSync) {
      chartSync.setPriceResolver(panelId, (time) => {
        const timeStr = typeof time === 'number' ? String(time) : time;
        // Search in line series data first
        for (const line of result.series) {
          const point = line.data.find((p) => {
            const lwcTime = toLwcTime(p.time_key);
            return String(lwcTime) === timeStr;
          });
          if (point) return point.value;
        }
        // Then search in histogram data
        if (result.histogram) {
          const point = result.histogram.data.find((p) => {
            const lwcTime = toLwcTime(p.time_key);
            return String(lwcTime) === timeStr;
          });
          if (point) return point.value;
        }
        return null;
      });
    }

    // Do NOT call fitContent() here — it would reset the time range and break sync.
    // The time range is controlled by the main chart via CanvasSyncManager.
  }, [result, panelId]);

  // Effect 3: Update height (when height changes)
  useEffect(() => {
    chartRef.current?.applyOptions({ height });
  }, [height]);

  return (
    <Box ref={containerRef} sx={{
      width: '100%',
      height,
      bgcolor: COLORS.bgSecondary,
      '& a[href*="tradingview"]': { display: 'none !important' },
      '& [class*="attribution"]': { display: 'none !important' },
    }} />
  );
};

const SubChart: React.FC<SubChartProps> = ({ results }) => {
  const subPanelHeights = useIndicatorStore((s) => s.subPanelHeights);

  if (results.length === 0) {
    return (
      <Box sx={{ minHeight: 40, bgcolor: COLORS.bgSecondary, display: 'flex', alignItems: 'center', justifyContent: 'center', color: COLORS.textMuted, fontSize: 11 }}>
        选择独立指标（MACD / RSI / KDJ 等）
      </Box>
    );
  }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
      {results.map((result) => {
        const panelHeight = subPanelHeights[result.id] ?? getDefaultHeight(result.id);
        return (
          <Box key={result.id} sx={{ position: 'relative' }}>
            <IndicatorSubPanel result={result} height={panelHeight} panelId={`sub-${result.id}`} />
          </Box>
        );
      })}
    </Box>
  );
};

export default SubChart;
