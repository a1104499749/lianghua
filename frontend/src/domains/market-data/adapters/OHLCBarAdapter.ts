/**
 * OHLCBarAdapter - American-style OHLC bar. Self-registers.
 */
import { type BarData, BarSeries, type IChartApi, type ISeriesApi, type Time } from 'lightweight-charts';
import type { KLineDataPoint } from '../types';
import { toLwcTime } from '../utils/toLwcTime';
import type { ChartTypeAdapter, IndicatorCompatibility } from './ChartTypeAdapter';
import { ChartTypeRegistry } from './ChartTypeRegistry';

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
