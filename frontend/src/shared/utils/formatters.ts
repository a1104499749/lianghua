/**
 * Formatters - 业务格式化（面向量化场景）
 * - 股票代码 → 展示名
 * - 收益率 / 年化 / Sharpe / MaxDrawdown
 * - 持仓 / 成交
 */

import { COLORS } from '@shared/config/constants';

/** Add market prefix to a bare code. */
export function formatStockCode(code: string): string {
  if (!code) return '-';
  if (code.includes('.')) return code;
  // Heuristic: 6 digits starting with 0/3 → SZ, 6 → SH
  if (/^0|^3/.test(code)) return `SZ.${code}`;
  return `SH.${code}`;
}

/** Strip the market prefix for display. */
export function displayStockCode(code: string): string {
  if (!code) return '-';
  return code.includes('.') ? code.split('.')[1] : code;
}

/** Format a return value with color hint. */
export function returnColor(value: number): string {
  if (value > 0) return COLORS.colorUp;
  if (value < 0) return COLORS.colorDown;
  return COLORS.textSecondary;
}

/** Format a return as signed percentage. */
export function formatReturn(value: number, decimals = 2): string {
  if (!Number.isFinite(value)) return '-';
  const sign = value > 0 ? '+' : '';
  return `${sign}${(value * 100).toFixed(decimals)}%`;
}

/** Format annualized return. */
export function formatAnnualized(value: number, decimals = 2): string {
  return formatReturn(value, decimals);
}

/** Format Sharpe ratio. */
export function formatSharpe(value: number): string {
  if (!Number.isFinite(value)) return '-';
  return value.toFixed(2);
}

/** Format max drawdown (always negative or zero). */
export function formatMaxDrawdown(value: number, decimals = 2): string {
  if (!Number.isFinite(value)) return '-';
  return `${(value * 100).toFixed(decimals)}%`;
}

/** Format a side as "+买入" / "-卖出". */
export function formatSide(side: 'BUY' | 'SELL' | string): string {
  if (side === 'BUY') return '+ 买入';
  if (side === 'SELL') return '- 卖出';
  return side;
}

/** Format a kline type for display. */
export function formatKlineType(t: string): string {
  const map: Record<string, string> = {
    K_1M: '1分钟',
    K_3M: '3分钟',
    K_5M: '5分钟',
    K_10M: '10分钟',
    K_15M: '15分钟',
    K_30M: '30分钟',
    K_60M: '60分钟',
    K_120M: '120分钟',
    K_DAY: '日K',
    K_WEEK: '周K',
    K_MON: '月K',
    K_QUARTER: '季K',
    K_YEAR: '年K',
  };
  return map[t] ?? t;
}
