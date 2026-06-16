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

export type ChartTypeVariant = 'kline' | 'equity-curve' | 'drawdown' | 'factor-distribution' | 'correlation';

export type Market = 'SH' | 'SZ' | 'HK' | 'US';

/**
 * 8 领域类型（与 @shared/config/domainNav 一致）
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §1.2
 */
export type DomainType =
  | 'market-data'
  | 'factor'
  | 'strategy'
  | 'backtest'
  | 'portfolio'
  | 'monitor'
  | 'report'
  | 'risk';

export const ALL_DOMAINS: DomainType[] = [
  'market-data',
  'factor',
  'strategy',
  'backtest',
  'portfolio',
  'monitor',
  'report',
  'risk',
];
