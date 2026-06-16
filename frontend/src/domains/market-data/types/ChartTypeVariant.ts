/**
 * Chart type variants for the K line domain.
 *
 * Aligned with ChartTypeAdapter.id — adding a new chart type means
 * adding a new value here and a new adapter under `adapters/`.
 */

export type ChartTypeVariant =
  | 'candlestick'
  | 'line'
  | 'heikin_ashi'
  | 'hollow_candle'
  | 'ohlc_bar'
  | 'area'
  | 'timeshare';
