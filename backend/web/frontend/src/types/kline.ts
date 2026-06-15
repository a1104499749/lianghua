/**
 * K-line (candlestick) related types.
 */

import type { KLinePeriod, OverlayMode } from './common';

/** Single K-line data point */
export interface KLineDataPoint {
  time_key: string; // Backend field name
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  turnover?: number;
}

/** K-line fetch parameters */
export interface KLineParams {
  type?: KLinePeriod;
  start?: string;
  end?: string;
  limit?: number;
}

/** K-line data with moving averages attached */
export interface KLineWithMAData extends KLineDataPoint {
  // time_key inherited from KLineDataPoint
  ma5?: number;
  ma10?: number;
  ma20?: number;
  ma60?: number;
  ema12?: number;
  ema26?: number;
}

/** Stock compare overlay mode — re-exported from common for convenience */
export type { OverlayMode };

/** Heikin-Ashi candlestick data point */
export interface HeikinAshiDataPoint {
  time_key: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

/** T02: Time-share data point (for intraday 5-min charts) */
export interface TimeShareDataPoint {
  time_key: string;
  price: number;
  avgPrice: number;
  volume: number;
}

/** OHLCV snapshot for the current bar (real-time display) */
export interface OHLCVSnapshot {
  open: number;
  high: number;
  low: number;
  close: number;
  prevClose?: number;
  change: number;
  changePercent: number;
  volume: number;
}

/** Indicator value at crosshair position */
export interface CrosshairIndicatorValue {
  label: string;
  value: number;
  color: string;
}

/** Visible range statistics (high/low within current viewport) */
export interface VisibleRangeStats {
  high: number;
  low: number;
}

/** Crosshair data point shown when hovering over a chart */
export interface CrosshairDataPoint {
  time_key: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  /** Overlay indicator values (MA, EMA, BOLL, etc.) at this time point */
  indicators?: CrosshairIndicatorValue[];
  /** Statistics for the currently visible time range */
  visibleRange?: VisibleRangeStats;
  /** Cursor pixel position relative to chart container (for tooltip positioning) */
  cursorPoint?: { x: number; y: number };
}

/** Trade marker annotation on the chart (LWC v5: arrowUp/arrowDown/circle/square) */
export interface TradeMarker {
  time_key: string;
  position: 'aboveBar' | 'belowBar' | 'inBar';
  color: string;
  shape: 'arrowUp' | 'arrowDown' | 'circle' | 'square';
  text: string;
}

/** Risk marker source categorization — controls marker color in the chart. */
export type RiskMarkerKind = 'stop_loss' | 'take_profit' | 'position_limit' | 'drawdown' | 'event';

/** Risk event marker shown on the K-line (stop-loss trigger, take-profit, etc.). */
export interface RiskMarker {
  /** Unique id (e.g. risk-rule id + time_key) */
  id: string;
  time_key: string;
  kind: RiskMarkerKind;
  /** Human-readable label, e.g. "止损触发 -3.5%" */
  text: string;
  /** Optional override; defaults are derived from `kind`. */
  color?: string;
  shape?: TradeMarker['shape'];
  position?: TradeMarker['position'];
}

/** Overlay stock state for chart comparison */
export interface OverlayStockState {
  code: string;
  name: string;
  color: string;
  mode: OverlayMode;
  visible: boolean;
}

/** Overlay stock configuration */
export interface OverlayStockConfig {
  code: string;
  name: string;
  color: string;
  mode: OverlayMode;
  visible: boolean;
}

/** K-line chart configuration */
export interface KLineChartConfig {
  showVolume: boolean;
  showGrid: boolean;
  showCrosshair: boolean;
  candleUpColor: string;
  candleDownColor: string;
  volumeUpColor: string;
  volumeDownColor: string;
  backgroundColor: string;
  textColor: string;
  gridColor: string;
}

/** Default K-line chart configuration */
export const DEFAULT_KLINE_CONFIG: KLineChartConfig = {
  showVolume: true,
  showGrid: true,
  showCrosshair: true,
  candleUpColor: '#f85149',
  candleDownColor: '#3fb950',
  volumeUpColor: 'rgba(248, 81, 73, 0.5)',
  volumeDownColor: 'rgba(63, 185, 80, 0.5)',
  backgroundColor: '#161b22',
  textColor: '#8b949e',
  gridColor: 'rgba(59, 130, 246, 0.1)',
};
