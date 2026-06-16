/**
 * HeikinAshiAdapter - Heikin-Ashi chart type. Pure function, self-registers.
 *
 * Formula:
 *   HA_Close = (Open + High + Low + Close) / 4
 *   HA_Open  = (Prev_HA_Open + Prev_HA_Close) / 2
 *   HA_High  = max(High, HA_Open, HA_Close)
 *   HA_Low   = min(Low, HA_Open, HA_Close)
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

class HeikinAshiAdapterImpl implements ChartTypeAdapter<CandlestickData<Time>> {
  id = 'heikin_ashi' as const;
  label = 'Heikin-Ashi';
  indicatorCompatibility: IndicatorCompatibility = 'full';
  showVolume = true;
  supportsOverlayStocks = true;

  transform(data: KLineDataPoint[]): CandlestickData<Time>[] {
    if (!data || data.length === 0) return [];
    const result: CandlestickData<Time>[] = new Array(data.length);
    for (let i = 0; i < data.length; i++) {
      const d = data[i];
      const haClose = (d.open + d.high + d.low + d.close) / 4;
      const haOpen = i === 0 ? (d.open + d.close) / 2 : (result[i - 1].open + result[i - 1].close) / 2;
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
