/**
 * OHLCBarAdapter — OHLC bar (American-style) chart type.
 *
 * Displays open/high/low/close as vertical bars with left/right ticks.
 *
 * T01: 基础架构
 * TODO: T02 面板重构后接入渲染层
 */

import {
  BarSeries,
  type BarData,
  type Time,
  type IChartApi,
  type ISeriesApi,
} from 'lightweight-charts';
import type { KLineDataPoint } from '@/types/kline';
import { ChartTypeRegistry } from './ChartTypeRegistry';
import type { ChartTypeAdapter, IndicatorCompatibility } from './ChartTypeAdapter';
import { toLwcTime } from '@/utils/timeFormat';

class OHLCBarAdapterImpl implements ChartTypeAdapter<BarData<Time>> {
  id = 'ohlc_bar' as const;
  label = 'OHLC美国线';
  indicatorCompatibility: IndicatorCompatibility = 'full';
  showVolume = true;
  supportsOverlayStocks = true;

  transform(data: KLineDataPoint[]): BarData<Time>[] {
    return data.map((d) => ({
      time: toLwcTime(d.time_key) as Time,
      open: d.open,
      high: d.high,
      low: d.low,
      close: d.close,
    }));
  }

  createSeries(chart: IChartApi, data: BarData<Time>[]): ISeriesApi<'Bar'> {
    const series = chart.addSeries(BarSeries, {
      upColor: '#f85149',
      downColor: '#3fb950',
      thinBars: false,
    });
    series.setData(data);
    return series;
  }

  updateSeries(series: ISeriesApi<'Bar'>, data: BarData<Time>[]): void {
    series.setData(data);
  }
}

export const OHLCBarAdapter = new OHLCBarAdapterImpl();
ChartTypeRegistry.register(OHLCBarAdapter);
