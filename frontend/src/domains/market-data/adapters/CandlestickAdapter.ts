/**
 * CandlestickAdapter - Standard candlestick chart type. Self-registers on import.
 */
import {
  type CandlestickData,
  CandlestickSeries,
  type IChartApi,
  type ISeriesApi,
  type Time,
} from 'lightweight-charts';
import type { KLineDataPoint } from '../types';
import { toLwcTime } from '../utils/toLwcTime';
import type { ChartTypeAdapter, IndicatorCompatibility } from './ChartTypeAdapter';
import { ChartTypeRegistry } from './ChartTypeRegistry';

class CandlestickAdapterImpl implements ChartTypeAdapter<CandlestickData<Time>> {
  id = 'candlestick' as const;
  label = 'K线';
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

export const CandlestickAdapter = new CandlestickAdapterImpl();
ChartTypeRegistry.register(CandlestickAdapter);
