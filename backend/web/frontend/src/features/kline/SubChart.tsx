/**
 * SubChart — Renders independent indicators below the main K-line chart.
 *
 * T02 refactored: Removed built-in PanelSeparator (now standalone).
 * Added CanvasSyncManager registration for cross-panel sync.
 * No longer renders volume (embedded in main chart).
 *
 * T02: 面板重构 — 成交量内嵌 + 面板容器 + 全局联动
 * TODO: T03 指标交互增强 / T04 画线工具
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

/** T02: Individual indicator panel — registers with CanvasSyncManager */
const IndicatorSubPanel: React.FC<{
  result: IndependentIndicatorResult;
  height: number;
  panelId: string;
}> = ({ result, height, panelId }) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<Map<string, ISeriesApi<'Line' | 'Histogram'>>>(new Map());

  // T02: CanvasSyncManager context (optional — safe when not wrapped)
  const chartSync = useOptionalChartSyncContext();

  useEffect(() => {
    if (!containerRef.current) return;

    if (chartRef.current) {
      // T02: Unregister before destroy
      if (chartSync) chartSync.unregisterChart(panelId);
      chartRef.current.remove();
      chartRef.current = null;
      seriesRef.current.clear();
    }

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
    });

    chartRef.current = chart;

    // T02: Register with CanvasSyncManager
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

    // Histogram series first
    if (result.histogram) {
      const histData: HistogramData<Time>[] = result.histogram.data.map((p) => ({
        time: p.time_key as Time, value: p.value, color: getHistogramColor(p.value),
      }));
      const histSeries = chart.addSeries(HistogramSeries, {
        priceFormat: { type: 'price', precision: 2, minMove: 0.01 },
        priceLineVisible: false, lastValueVisible: false,
      });
      histSeries.setData(histData);
      seriesRef.current.set(result.histogram.id, histSeries as ISeriesApi<'Histogram'>);
    }

    // Line series
    for (const line of result.series) {
      const lineData: LineData<Time>[] = line.data.map((p) => ({
        time: p.time_key as Time, value: p.value,
      }));
      const lineSeries = chart.addSeries(LineSeries, {
        color: line.color, lineWidth: 1, priceLineVisible: false,
        lastValueVisible: false, crosshairMarkerVisible: true,
      });
      lineSeries.setData(lineData);
      seriesRef.current.set(line.id, lineSeries as ISeriesApi<'Line'>);
    }

    // Notify sync manager of the first series for crosshair sync
    if (chartSync && seriesRef.current.size > 0) {
      const firstSeries = seriesRef.current.values().next().value;
      if (firstSeries) {
        chartSync.setMainSeries(panelId, firstSeries as ISeriesApi<SeriesType>);
      }
    }

    chart.timeScale().fitContent();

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

    return () => {
      resizeObserver.disconnect();
      brandingObserver.disconnect();
      if (chartSync) chartSync.unregisterChart(panelId);
      chart.remove();
      chartRef.current = null;
      seriesRef.current.clear();
    };
  }, [result, height, panelId]); // eslint-disable-line react-hooks/exhaustive-deps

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
