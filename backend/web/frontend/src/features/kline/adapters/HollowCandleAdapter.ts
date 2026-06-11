/**
 * HollowCandleAdapter — Hollow candlestick chart type.
 *
 * Hollow candles: up candles have transparent fill (hollow), green border;
 * down candles are solid filled red.
 *
 * T01: 基础架构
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

class HollowCandleAdapterImpl implements ChartTypeAdapter<CandlestickData<Time>> {
  id = 'hollow_candle' as const;
  label = '空心蜡烛';
  indicatorCompatibility: IndicatorCompatibility = 'full';
  showVolume = true;
  supportsOverlayStocks = true;

  transform(data: KLineDataPoint[]): CandlestickData<Time>[] {
    return data.map((d) => ({
      time: toLwcTime(d.time_key) as Time,
      open: d.open,
      high: d.high,
      low: d.low,
      close: d.close,
    }));
  }

  createSeries(chart: IChartApi, data: CandlestickData<Time>[]): ISeriesApi<'Candlestick'> {
    const series = chart.addSeries(CandlestickSeries, {
      // Hollow: up candle = transparent fill, green border
      upColor: 'transparent',
      downColor: '#ef4444',
      borderUpColor: '#22c55e',
      borderDownColor: '#ef4444',
      wickUpColor: '#22c55e',
      wickDownColor: '#ef4444',
    });
    series.setData(data);
    return series;
  }

  updateSeries(series: ISeriesApi<'Candlestick'>, data: CandlestickData<Time>[]): void {
    series.setData(data);
  }
}

export const HollowCandleAdapter = new HollowCandleAdapterImpl();
ChartTypeRegistry.register(HollowCandleAdapter);
