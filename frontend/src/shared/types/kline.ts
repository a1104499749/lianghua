/**
 * K 线相关共享类型（8 领域共用）
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.6 + §5.2
 * 4 条数据流通道：markers / overlayLines / overlayStocks / WebSocket
 *
 * 这些类型不依赖任何领域业务，纯数据结构定义。
 */

/**
 * Marker 来源（对应后端 BFF 聚合的 6 个领域）
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §8.1
 */
export type MarkerSource = 'factor' | 'strategy' | 'portfolio' | 'risk' | 'backtest' | 'monitor';

/**
 * Marker 在 K 线上的位置（对齐 lightweight-charts SeriesMarkerPosition）
 */
export type MarkerPosition = 'aboveBar' | 'belowBar' | 'inBar';

/**
 * Marker 形状（对齐 lightweight-charts SeriesMarkerShape）
 */
export type MarkerShape = 'circle' | 'square' | 'arrowUp' | 'arrowDown';

/**
 * K 线 Marker（BFF 聚合后的统一格式）
 *
 * 后端 GET /api/v1/market_data/kline/{code}/markers?sources=...
 * 返回此类型数组。
 */
export interface KLineMarker {
  /** 时间戳（与 K 线 time_key 对齐） */
  time: string | number;
  /** 位置：上方/下方/图中 */
  position: MarkerPosition;
  /** 颜色（hex 或 css color） */
  color: string;
  /** 形状 */
  shape: MarkerShape;
  /** 显示文本（可选） */
  text?: string;
  /** 来源（用于筛选/图例） */
  source: MarkerSource;
  /** 原始数据（领域专属，前端不解析） */
  raw?: unknown;
}

/**
 * 叠加线（因子值时序等）
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.6 overlayLines 通道
 */
export interface OverlayLine {
  /** 线名称（用于图例） */
  name: string;
  /** 颜色 */
  color: string;
  /** 线宽（默认 1） */
  lineWidth?: number;
  /** 线型（默认 solid） */
  lineStyle?: 'solid' | 'dashed' | 'dotted';
  /** 数据点 */
  data: Array<{ time: string | number; value: number }>;
}

/**
 * 叠加股票（用户选择叠加另一只股票的 K 线）
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.6 overlayStocks 通道
 */
export interface OverlayStock {
  /** 股票代码 */
  symbol: string;
  /** 显示名称 */
  name: string;
  /** 颜色 */
  color: string;
  /** K 线数据 */
  data: Array<{
    time: string | number;
    open: number;
    high: number;
    low: number;
    close: number;
    volume?: number;
  }>;
}

/**
 * Marker 来源的显示配置（颜色/形状/标签）
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §5.2.2
 */
export const MARKER_SOURCE_CONFIG: Record<
  MarkerSource,
  {
    label: string;
    color: string;
    shape: MarkerShape;
    emoji: string;
  }
> = {
  factor: { label: '因子信号', color: '#22c55e', shape: 'circle', emoji: '🟢' },
  strategy: { label: '策略信号', color: '#22c55e', shape: 'arrowUp', emoji: '🟢' },
  portfolio: { label: '持仓买卖', color: '#3b82f6', shape: 'arrowUp', emoji: '🔵' },
  risk: { label: '风险事件', color: '#ef4444', shape: 'circle', emoji: '🔴' },
  backtest: { label: '回测交易', color: '#eab308', shape: 'circle', emoji: '🟡' },
  monitor: { label: '预警事件', color: '#f97316', shape: 'square', emoji: '🟠' },
};

/**
 * 所有 Marker 来源（用于遍历）
 */
export const ALL_MARKER_SOURCES: MarkerSource[] = ['factor', 'strategy', 'portfolio', 'risk', 'backtest', 'monitor'];
