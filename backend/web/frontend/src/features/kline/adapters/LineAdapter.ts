/**
 * LineAdapter — Line chart type (close price only).
 *
 * T01: 基础架构
 * TODO: T02 面板重构后接入渲染层
 */

import {
  LineSeries,
  type LineData,
  type Time,
  type IChartApi,
  type ISeriesApi,
} from 'lightweight-charts';
import type { KLineDataPoint } from '@/types/kline';
import { ChartTypeRegistry } from './ChartTypeRegistry';
import type { ChartTypeAdapter, IndicatorCompatibility } from './ChartTypeAdapter';
import { toLwcTime } from '@/utils/timeFormat';

class LineAdapterImpl implements ChartTypeAdapter<LineData<Time>> {
  id = 'line' as const;
  label = '折线图';
  indicatorCompatibility: IndicatorCompatibility = 'full';
  showVolume = true;
  supportsOverlayStocks = true;

  transform(data: KLineDataPoint[]): LineData<Time>[] {
    return data.map((d) => ({
      time: toLwcTime(d.time_key) as Time,
      value: d.close,
    }));
  }

  createSeries(chart: IChartApi, data: LineData<Time>[]): ISeriesApi<'Line'> {
    const series = chart.addSeries(LineSeries, {
      color: '#3b82f6',
      lineWidth: 2,
      crosshairMarkerVisible: true,
      crosshairMarkerRadius: 4,
    });
    series.setData(data);
    return series;
  }

  updateSeries(series: ISeriesApi<'Line'>, data: LineData<Time>[]): void {
    series.setData(data);
  }
}

export const LineAdapter = new LineAdapterImpl();
ChartTypeRegistry.register(LineAdapter);
