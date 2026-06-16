/**
 * 通用类型
 */

export type WsStatus = 'connected' | 'disconnected' | 'connecting';

export type ToastType = 'info' | 'success' | 'warning' | 'error';

export interface Toast {
  id: string;
  message: string;
  type: ToastType;
  duration?: number;
}

export type OverlayMode = 'always' | 'hover' | 'never';

export type ChartTypeVariant =
  | 'kline'
  | 'equity-curve'
  | 'drawdown'
  | 'factor-distribution'
  | 'correlation';

export type Market = 'SH' | 'SZ' | 'HK' | 'US';
