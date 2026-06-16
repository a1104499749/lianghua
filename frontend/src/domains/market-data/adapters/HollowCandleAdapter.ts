/**
 * HollowCandleAdapter - Hollow candlestick. Self-registers.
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
