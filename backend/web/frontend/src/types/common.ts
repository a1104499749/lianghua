/**
 * Common types shared across the application.
 */

/** Market identifiers */
export type MarketType = 'SH' | 'SZ' | 'HK' | 'US';

/** K-line period types matching backend API */
export type KLinePeriod =
  | '1m'
  | '3m'
  | '5m'
  | '10m'
  | '15m'
  | '30m'
  | '60m'
  | '120m'
  | 'day'
  | 'week'
  | 'month'
  | 'quarter'
  | 'year';

/** K-line granularity for stats API */
export type GranularityType =
  | 'K_1M'
  | 'K_3M'
  | 'K_5M'
  | 'K_10M'
  | 'K_15M'
  | 'K_30M'
  | 'K_60M'
  | 'K_120M'
  | 'K_DAY'
  | 'K_WEEK'
  | 'K_MON'
  | 'K_QUARTER'
  | 'K_YEAR';

/** Time range presets */
export type TimeRangePreset = '30d' | '90d' | '1y' | '3y';

/** Toast notification types */
export type ToastType = 'success' | 'error' | 'warning' | 'info';

/** WebSocket connection status */
export type WsStatus = 'connecting' | 'connected' | 'disconnected';

/** Active module identifier */
export type ActiveModule =
  | 'kline'
  | 'backtest'
  | 'alert'
  | 'stats'
  | 'factor'
  | 'trades'
  | 'dashboard'
  | 'finance';

/** Chart display type variants (P2: expanded to 7 types) */
export type ChartTypeVariant =
  | 'candlestick'
  | 'line'
  | 'heikin_ashi'
  | 'hollow_candle'
  | 'ohlc_bar'
  | 'area'
  | 'timeshare';

/** Stock overlay comparison mode */
export type OverlayMode = 'absolute' | 'normalized' | 'percent';

/** WebSocket progress event payload */
export interface WsProgressEvent {
  task_id: string;
  progress: number;
  status: 'running' | 'done' | 'error';
  detail?: string;
  current?: number;
  total?: number;
}

/** Generic API response wrapper */
export interface ApiResponse<T> {
  success: boolean;
  data: T;
  message?: string;
  error?: string;
}

/** Paginated API response */
export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
}

/** Generic sort direction */
export type SortDirection = 'asc' | 'desc';

/** Generic table column definition */
export interface TableColumn<T = Record<string, unknown>> {
  id: string;
  label: string;
  minWidth?: number;
  align?: 'left' | 'center' | 'right';
  format?: (value: unknown, row: T) => string;
  sortable?: boolean;
}

/** Chart time value pair */
export interface TimeValuePoint {
  time: string | number;
  value: number;
}

/** Generic date range filter */
export interface DateRange {
  startDate: string;
  endDate: string;
}

/** K-line period shorthand (uppercase variant for UI) */
export type PeriodType = '1M' | '5M' | '30M' | '60M' | 'day' | 'week' | 'month';

/** WebSocket subscribe request payload */
export interface WsSubscribeRequest {
  action: 'subscribe' | 'unsubscribe';
  channels: string[];
  codes?: string[];
}

/** Generic sorting config */
export interface SortConfig {
  field: string;
  direction: SortDirection;
}

/** Generic pagination params for API requests */
export interface PaginationParams {
  page: number;
  pageSize: number;
}
