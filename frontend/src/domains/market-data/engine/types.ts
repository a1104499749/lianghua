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

import type { ChartTypeVariant, IndicatorType, KLineDataPoint } from '../types';
import type { MarkerProvider } from './core';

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

/** 单个指标在十字光标处的数值 */
export interface CrosshairIndicatorValue {
  /** 所属指标 ID，如 "MACD", "MA" */
  indicatorId: string;
  /** 显示名，如 "MACD-DIF" / "MA5" */
  label: string;
  value: number;
  color: string;
}

/** 十字光标数据点（OHLCV + 所有指标值） */
export interface CrosshairDataPoint {
  time_key: string;
  /** 子图上悬停时为 NaN */
  open: number;
  /** 子图上悬停时为 NaN */
  high: number;
  /** 子图上悬停时为 NaN */
  low: number;
  /** 子图上悬停时为 NaN */
  close: number;
  /** 子图上悬停时为 NaN */
  volume: number;
  /** 所有指标在光标处的值（主图叠加 + 子图独立） */
  indicators: CrosshairIndicatorValue[];
  /** 可视范围高低价 */
  visibleRange?: { high: number; low: number };
  /** 光标像素位置（相对 chart 容器） */
  cursorPoint?: { x: number; y: number };
}

/** 单个十字标签项（用于 CrosshairLabels 组件渲染） */
export interface CrosshairLabelItem {
  /** 所属指标 ID，如 "MA", "MACD" */
  indicatorId: string;
  /** 系列 ID，如 "MA_p1", "MACD_DIF" */
  seriesId: string;
  /** 显示名，如 "MA5", "DIF" */
  label: string;
  /** 数值 */
  value: number;
  /** 颜色（与线条一致） */
  color: string;
  /** X 坐标（十字线位置，相对 chart 容器） */
  x: number;
  /** Y 坐标（交点位置，含 pane 偏移，相对 chart 容器） */
  y: number;
  /** 所在 pane 索引 */
  paneIndex: number;
}

/** Crosshair 订阅回调类型 */
export type CrosshairSubscriber = (
  data: CrosshairDataPoint | null,
  labels: CrosshairLabelItem[],
) => void;



/** 单个指标配置（来自 store，由 Container 桥接到 Engine） */
export interface IndicatorConfigProp {
  /** 指标类型，如 'MA' | 'MACD' | 'RSI' */
  type: string;
  /** 是否启用 */
  enabled: boolean;
  /** 指标参数 */
  params: number[];
}

export interface KLineChartEngineProps {
  data: KLineDataPoint[];
  chartType: ChartTypeVariant;
  marketId: 'ashare' | 'hkstock' | 'usstock';
  width?: number;
  height?: number;
  /** 主图 pane 固定高度（含成交量）。设置后主图不再自适应拉伸。 */
  mainPaneHeight?: number;
  /** 副图默认高度。设置后所有独立指标副图使用此高度。 */
  subPaneHeight?: number;
  /** 股票标识，变化时重置 crosshair（切换股票时清除旧位置） */
  symbolKey?: string;
  /** 指标缓存 key（如 "code_period_adjust"），用于跨周期 LRU 缓存 */
  indicatorCacheKey?: string;
  /** V2 风格交易 markers（内部转 TradeMarkerProvider） */
  markers?: TradeMarker[];
  /** v3.0 风格领域 MarkerProvider（factor/strategy/portfolio/risk/...） */
  markerProviders?: MarkerProvider[];
  overlayLines?: OverlayLine[];
  independentResults?: IndependentResult[];
  /** 指标配置列表（overlay + independent，由 Engine 内部分发） */
  indicators?: IndicatorConfigProp[];
  onCrosshairUpdate?: (data: CrosshairDataPoint | null) => void;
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
  /**
   * 时间轴类型标识，'daily' 或 'intraday'。
   * 变化时强制重建 chart（LWC 的时间轴类型在首次 setData 后锁定，
   * BusinessDay 与 UTCTimestamp 互转必须重建 series/chart）。
   */
  timeScaleKey?: 'daily' | 'intraday';
  /**
   * 昨收价（分时图用）。
   * 设置后在主图上绘制一条虚线基准线，颜色为 text-tertiary。
   */
  prevClosePrice?: number;
  /**
   * 是否为分时图模式。
   * 为 true 时：
   *   - 隐藏默认价格线
   *   - 启用昨收基准线（若 prevClosePrice 提供）
   *   - 时间轴显示为分时格式（HH:mm）
   */
  isTimeSharing?: boolean;
}
