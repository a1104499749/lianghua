/**
 * AreaAdapter - Filled line area chart. Self-registers.
 */
import {
  AreaSeries,
  type AreaData,
  type Time,
  type IChartApi,
  type ISeriesApi,
} from 'lightweight-charts';
import type { KLineDataPoint } from '../types';
import type { ChartTypeAdapter, IndicatorCompatibility } from './ChartTypeAdapter';
import { toLwcTime } from '../utils/toLwcTime';
import { ChartTypeRegistry } from './ChartTypeRegistry';

class AreaAdapterImpl implements ChartTypeAdapter<AreaData<Time>> {
  id = 'area' as const;
  label = '面积图';
  indicatorCompatibility: IndicatorCompatibility = 'full';
  showVolume = true;
  supportsOverlayStocks = true;

  transform(data: KLineDataPoint[]): AreaData<Time>[] {
    return data.map((d) => ({ time: toLwcTime(d.time_key) as Time, value: d.close }));
  }

  createSeries(chart: IChartApi, data: AreaData<Time>[]): ISeriesApi<'Area'> {
    const series = chart.addSeries(AreaSeries, {
      lineColor: '#3b82f6',
      topColor: 'rgba(59, 130, 246, 0.28)',
      bottomColor: 'rgba(59, 130, 246, 0.02)',
      lineWidth: 2,
    });
    series.setData(data);
    return series;
  }

  updateSeries(series: ISeriesApi<'Area'>, data: AreaData<Time>[]): void {
    series.setData(data);
  }
}

export const AreaAdapter = new AreaAdapterImpl();
ChartTypeRegistry.register(AreaAdapter);
