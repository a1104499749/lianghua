/**
 * TimeShareAdapter — Intraday time-share chart type.
 *
 * Renders as an area chart with price line + average price line.
 * Uses K_5M data (filtered for trading hours).
 * Limited indicator support: overlay_only.
 *
 * T01: 基础架构
 * TODO: T02 面板重构后接入渲染层
 */

import {
  AreaSeries,
  type AreaData,
  type Time,
  type IChartApi,
  type ISeriesApi,
} from 'lightweight-charts';
import type { KLineDataPoint } from '@/types/kline';
import { ChartTypeRegistry } from './ChartTypeRegistry';
import type { ChartTypeAdapter, IndicatorCompatibility } from './ChartTypeAdapter';
import { toLwcTime } from '@/utils/timeFormat';

class TimeShareAdapterImpl implements ChartTypeAdapter<AreaData<Time>> {
  id = 'timeshare' as const;
  label = '分时图';
  indicatorCompatibility: IndicatorCompatibility = 'overlay_only';
  showVolume = true;
  supportsOverlayStocks = false;

  transform(data: KLineDataPoint[]): AreaData<Time>[] {
    return data.map((d) => ({
      time: toLwcTime(d.time_key) as Time,
      value: d.close,
    }));
  }

  createSeries(chart: IChartApi, data: AreaData<Time>[]): ISeriesApi<'Area'> {
    const series = chart.addSeries(AreaSeries, {
      lineColor: '#3b82f6',
      topColor: 'rgba(59, 130, 246, 0.20)',
      bottomColor: 'rgba(59, 130, 246, 0.01)',
      lineWidth: 2,
    });
    series.setData(data);
    return series;
  }

  updateSeries(series: ISeriesApi<'Area'>, data: AreaData<Time>[]): void {
    series.setData(data);
  }
}

export const TimeShareAdapter = new TimeShareAdapterImpl();
ChartTypeRegistry.register(TimeShareAdapter);
