/**
 * ChartTypeAdapter - Core adapter interface for chart type abstraction.
 *
 * Every chart type (candlestick, line, heikin-ashi, hollow candle, OHLC bar,
 * area, timeshare) implements this interface and self-registers with
 * ChartTypeRegistry in its constructor (side-effect import).
 *
 * Engine layer (`engine/`) consumes these adapters. Container layer
 * (`components/`) is the only place that calls createSeries() — the
 * Adapter's `transform` is pure and testable in isolation.
 */
import type {
  IChartApi,
  ISeriesApi,
  SeriesType,
  DeepPartial,
  ChartOptions,
} from 'lightweight-charts';
import type { KLineDataPoint, ChartTypeVariant, IndicatorCompatibility } from '../types';

export type { IndicatorCompatibility };

export interface ChartTypeAdapter<T = unknown> {
  id: ChartTypeVariant;
  label: string;
  transform(data: KLineDataPoint[]): T[];
  createSeries(chart: IChartApi, data: T[]): ISeriesApi<SeriesType>;
  updateSeries?(series: ISeriesApi<SeriesType>, data: T[]): void;
  indicatorCompatibility: IndicatorCompatibility;
  showVolume: boolean;
  chartOptionsOverrides?: DeepPartial<ChartOptions>;
  supportsOverlayStocks: boolean;
}
