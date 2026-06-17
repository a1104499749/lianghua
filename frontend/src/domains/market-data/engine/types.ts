/**
 * Engine contract types - shared by Engine and Container.
 *
 * `KLineChartEngine` is a pure rendering kernel. It receives:
 *   - KLineDataPoint[]: the raw backend data
 *   - ChartTypeVariant: which chart type to render
 *   - markers[] / overlayLines[] / independentResults[]: pre-computed decorations
 *   - markerProviders[]: v3.0 风格领域 Provider（factor/strategy/...）
 *   - onCrosshairUpdate: pure-data callback (no trade/note/event coupling)
 *
 * The Container layer (`components/KLineChartContainer.tsx`) bridges V2 stores
 * (useTradeStore, useNoteStore) into these pure props. This is the heart of
 * the Engine/Container split.
 */
import type { MarkerProvider } from './core';
import type { ChartTypeVariant, IndicatorType, KLineDataPoint } from '../types';

/** A trade marker to overlay on the chart (buy/sell arrows). */
export interface TradeMarker {
  time: string | number;
  side: 'BUY' | 'SELL';
  price: number;
  quantity: number;
  note?: string;
}

/** An overlay line (e.g. moving average) drawn on the main chart. */
export interface OverlayLine {
  name: string;
  color: string;
  lineWidth?: number;
  data: Array<{ time: string | number; value: number }>;
}

/** An independent indicator sub-pane result (e.g. MACD, RSI). */
export interface IndependentResult {
  name: string;
  type: IndicatorType;
  data: Array<{ time: string | number; value: number; color?: string }>;
  paneHeight?: number;
}

/** Pure callback for crosshair updates. */
export interface CrosshairUpdate {
  time: string | number | null;
  price: number | null;
  open?: number;
  high?: number;
  low?: number;
  close?: number;
  volume?: number;
}

export interface KLineChartEngineProps {
  data: KLineDataPoint[];
  chartType: ChartTypeVariant;
  marketId: 'ashare' | 'hkstock' | 'usstock';
  width?: number;
  height?: number;
  /** V2 风格交易 markers（内部转 TradeMarkerProvider） */
  markers?: TradeMarker[];
  /** v3.0 风格领域 MarkerProvider（factor/strategy/portfolio/risk/...） */
  markerProviders?: MarkerProvider[];
  overlayLines?: OverlayLine[];
  independentResults?: IndependentResult[];
  onCrosshairUpdate?: (u: CrosshairUpdate) => void;
}
