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
  /** 自定义颜色（覆盖默认涨跌色） */
  color?: string;
  /** 自定义形状（覆盖默认箭头） */
  shape?: 'circle' | 'square' | 'arrowUp' | 'arrowDown';
  /** 自定义位置（覆盖默认 aboveBar/belowBar） */
  position?: 'aboveBar' | 'belowBar' | 'inBar';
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

/** 叠加指标数值 */
export interface OverlayValue {
  name: string;
  value: number;
  color?: string;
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
  /** Canvas 坐标（用于 UI 智能避让 / 精确位置计算） */
  cursorPoint?: { x: number; y: number };
  /** 主图叠加指标数值（MA/BOLL/因子时序等） */
  overlayValues?: OverlayValue[];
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
  /** 是否显示成交量副图（默认 true） */
  showVolume?: boolean;
  /** 是否显示网格（默认 true） */
  showGrid?: boolean;
  /** 十字光标是否启用 Magnet 模式（默认 true） */
  crosshairMagnet?: boolean;
  /**
   * Chart 实例就绪回调（用于外部接入视口扩容等高级功能）
   * - 每次 chart 重建时会触发（包括高度/宽度/crosshairMagnet 等变化时）
   * - 注意：实现方应使用 ref 缓存 chart 实例，避免误判多次创建
   */
  onChartReady?: (chart: import('lightweight-charts').IChartApi) => void;
  /** 实时更新最后一根 K 线(v2.1 方式 C) */
  realtimeBar?: KLineDataPoint;
}
