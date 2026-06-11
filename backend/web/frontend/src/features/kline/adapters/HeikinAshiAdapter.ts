/**
 * HeikinAshiAdapter — Heikin-Ashi chart type.
 *
 * Integrates the Heikin-Ashi calculation logic previously in useHeikinAshi.ts.
 * HA candles replace standard OHLC with smoothed values for trend clarity.
 *
 * Formula:
 *   HA_Close = (Open + High + Low + Close) / 4
 *   HA_Open  = (Prev_HA_Open + Prev_HA_Close) / 2
 *   HA_High  = max(High, HA_Open, HA_Close)
 *   HA_Low   = min(Low, HA_Open, HA_Close)
 *
 * T01: 基础架构 — 整合 useHeikinAshi 逻辑
 * TODO: T02 面板重构后接入渲染层
 */

import {
  CandlestickSeries,
  type CandlestickData,
  type Time,
  type IChartApi,
  type ISeriesApi,
} from 'lightweight-charts';
import type { KLineDataPoint } from '@/types/kline';
import { ChartTypeRegistry } from './ChartTypeRegistry';
import type { ChartTypeAdapter, IndicatorCompatibility } from './ChartTypeAdapter';
import { toLwcTime } from '@/utils/timeFormat';

class HeikinAshiAdapterImpl implements ChartTypeAdapter<CandlestickData<Time>> {
  id = 'heikin_ashi' as const;
  label = 'Heikin-Ashi';
  indicatorCompatibility: IndicatorCompatibility = 'full';
  showVolume = true;
  supportsOverlayStocks = true;

  /**
   * Pure-function implementation of Heikin-Ashi computation.
   * Migrated from useHeikinAshi.ts.
   */
  transform(data: KLineDataPoint[]): CandlestickData<Time>[] {
    if (!data || data.length === 0) return [];

    const result: CandlestickData<Time>[] = new Array(data.length);

    for (let i = 0; i < data.length; i++) {
      const d = data[i];

      // HA_Close = (O + H + L + C) / 4
      const haClose = (d.open + d.high + d.low + d.close) / 4;

      // HA_Open: first candle uses (Open + Close) / 2
      let haOpen: number;
      if (i === 0) {
        haOpen = (d.open + d.close) / 2;
      } else {
        haOpen = (result[i - 1].open + result[i - 1].close) / 2;
      }

      // HA_High = max(H, HA_Open, HA_Close) | HA_Low = min(L, HA_Open, HA_Close)
      const haHigh = Math.max(d.high, haOpen, haClose);
      const haLow = Math.min(d.low, haOpen, haClose);

      result[i] = {
        time: toLwcTime(d.time_key) as Time,
        open: haOpen,
        high: haHigh,
        low: haLow,
        close: haClose,
      };
    }

    return result;
  }

  createSeries(chart: IChartApi, data: CandlestickData<Time>[]): ISeriesApi<'Candlestick'> {
    const series = chart.addSeries(CandlestickSeries, {
      // Heikin-Ashi typically uses the same colors as standard candles
      upColor: '#f85149',
      downColor: '#3fb950',
      borderUpColor: '#f85149',
      borderDownColor: '#3fb950',
      wickUpColor: '#f85149',
      wickDownColor: '#3fb950',
    });
    series.setData(data);
    return series;
  }

  updateSeries(series: ISeriesApi<'Candlestick'>, data: CandlestickData<Time>[]): void {
    series.setData(data);
  }
}

export const HeikinAshiAdapter = new HeikinAshiAdapterImpl();
ChartTypeRegistry.register(HeikinAshiAdapter);
