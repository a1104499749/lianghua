/**
 * KLineChartEngine - Pure lightweight-charts rendering kernel.
 *
 * Architecture:
 *   - Single createChart() instance
 *   - Pane 0: Main chart (candlestick + overlay indicators + volume)
 *   - Pane 1+: Independent indicator panes (MACD, RSI, etc.)
 *   - Native crosshair/timeScale sync across all panes
 *
 * This Engine is INTENTIONALLY STORE-AGNOSTIC. It does NOT import:
 *   - useTradeStore / useNoteStore / useEventStore / useRiskStore
 *   - any orval-generated hook
 *   - any business domain state
 *
 * All data dependencies are passed in as props. The Container layer
 * (`components/KLineChartContainer.tsx`) is responsible for bridging
 * V2 stores to these pure props.
 */

import {
  CrosshairMode,
  createChart,
  HistogramSeries,
  type IChartApi,
  LineSeries,
  type MouseEventParams,
  type Time,
} from 'lightweight-charts';
import type React from 'react';
import { useEffect, useRef, useState } from 'react';
import { ChartTypeRegistry } from '../adapters';
import { MarketRegistry } from '../markets/MarketRegistry';
import { toLwcTime } from '../utils/toLwcTime';
import type { CrosshairUpdate, KLineChartEngineProps } from './types';

// 关键：从 barrel `../adapters` 导入会触发 ./adapters/index.ts 内的 side-effect
// 7 个 adapter 类的自注册。若直接 import 'ChartTypeRegistry'（只拿类），
// barrel 不会执行，注册表为空 → "No adapter registered for chart type 'candlestick'"。
// 依据：docs/技术栈升级-2026-06-16.md §4.3 (regression test)

export const KLineChartEngine: React.FC<KLineChartEngineProps> = ({
  data,
  chartType,
  marketId,
  width,
  height = 500,
  markers = [],
  overlayLines = [],
  onCrosshairUpdate,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Initialize chart once
  useEffect(() => {
    if (!containerRef.current) return;
    try {
      const market = MarketRegistry.getAll().find((m) => m.id === marketId) ?? MarketRegistry.getDefault();
      const adapter = ChartTypeRegistry.get(chartType);
      const chart = createChart(containerRef.current, {
        layout: {
          background: { color: market.colors.bgColor },
          textColor: market.colors.textMain,
        },
        grid: {
          vertLines: { color: market.colors.gridColor },
          horzLines: { color: market.colors.gridColor },
        },
        crosshair: { mode: CrosshairMode.Normal },
        rightPriceScale: { borderColor: market.colors.gridColor },
        timeScale: { borderColor: market.colors.gridColor, timeVisible: true, secondsVisible: false },
        width: width ?? containerRef.current.clientWidth,
        height,
        ...(adapter.chartOptionsOverrides ?? {}),
      });
      chartRef.current = chart;

      // Wire crosshair
      if (onCrosshairUpdate) {
        chart.subscribeCrosshairMove((param: MouseEventParams) => {
          const update: CrosshairUpdate = {
            time: param.time as string | number | null,
            price: (param.point?.y ?? null) as number | null,
          };
          if (param.seriesData) {
            const seriesArr = Object.values(param.seriesData);
            const first = seriesArr[0] as Record<string, number> | undefined;
            if (first) {
              if ('open' in first) update.open = first.open;
              if ('high' in first) update.high = first.high;
              if ('low' in first) update.low = first.low;
              if ('close' in first) update.close = first.close;
            }
          }
          onCrosshairUpdate(update);
        });
      }

      return () => {
        chart.remove();
        chartRef.current = null;
      };
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [marketId, height, width]); // intentionally excluding chartType/data: re-mounted via separate effect

  // Re-render when chart type or data changes
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;
    try {
      const adapter = ChartTypeRegistry.get(chartType);
      const series = adapter.createSeries(chart, adapter.transform(data));

      // Volume histogram
      if (adapter.showVolume) {
        const market = MarketRegistry.getAll().find((m) => m.id === marketId) ?? MarketRegistry.getDefault();
        const volSeries = chart.addSeries(HistogramSeries, {
          priceFormat: { type: 'volume' },
          priceScaleId: 'volume',
          color: market.colors.volumeUp,
        });
        volSeries.priceScale().applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });
        volSeries.setData(
          data.map((d) => ({
            time: toLwcTime(d.time_key) as Time,
            value: d.volume,
            color: d.close >= d.open ? market.colors.volumeUp : market.colors.volumeDown,
          })),
        );
      }

      // Overlay lines
      for (const line of overlayLines) {
        const olSeries = chart.addSeries(LineSeries, {
          color: line.color,
          lineWidth: (line.lineWidth ?? 1) as 1,
        });
        olSeries.setData(line.data.map((p) => ({ time: toLwcTime(p.time) as Time, value: p.value })));
      }

      // Trade markers (set on the main series)
      if (markers.length > 0 && 'setMarkers' in series) {
        (series as unknown as { setMarkers: (m: unknown[]) => void }).setMarkers(
          markers.map((m) => ({
            time: toLwcTime(m.time) as Time,
            position: m.side === 'BUY' ? 'belowBar' : 'aboveBar',
            color: m.side === 'BUY' ? '#22c55e' : '#ef4444',
            shape: m.side === 'BUY' ? 'arrowUp' : 'arrowDown',
            text: m.note ?? `${m.side} ${m.quantity}`,
          })),
        );
      }

      chart.timeScale().fitContent();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [chartType, data, overlayLines, markers, marketId]);

  if (error) {
    return (
      <div className="flex h-full w-full items-center justify-center p-2 text-xs text-destructive">
        KLine engine error: {error}
      </div>
    );
  }
  return <div ref={containerRef} className="h-full w-full" style={{ height }} />;
};

export default KLineChartEngine;
