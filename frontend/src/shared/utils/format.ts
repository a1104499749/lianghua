/**
 * 格式化工具
 * - 数字 / 百分比 / 成交量（中式 亿/万 单位）
 * - 金额 / 比率
 * - 时间（依赖 date-fns）
 */

import { format } from 'date-fns';

/** Format a number to fixed decimal places. */
export function formatNumber(num: number, decimals = 2): string {
  if (!Number.isFinite(num)) return '-';
  return num.toFixed(decimals);
}

/** Format a decimal ratio as percentage (0.0523 → "5.23%"). */
export function formatPercent(num: number, decimals = 2): string {
  if (!Number.isFinite(num)) return '-';
  return `${(num * 100).toFixed(decimals)}%`;
}

/** Format trading volume with Chinese unit suffixes. */
export function formatVolume(volume: number): string {
  if (!Number.isFinite(volume)) return '-';
  if (volume >= 1_0000_0000) return `${(volume / 1_0000_0000).toFixed(2)}亿`;
  if (volume >= 1_0000) return `${(volume / 1_0000).toFixed(2)}万`;
  return volume.toLocaleString('zh-CN');
}

/** Format money with Chinese unit suffixes + ¥ prefix. */
export function formatMoney(amount: number, withSymbol = true): string {
  if (!Number.isFinite(amount)) return '-';
  const prefix = withSymbol ? '¥' : '';
  const abs = Math.abs(amount);
  if (abs >= 1_0000_0000) return `${prefix}${(amount / 1_0000_0000).toFixed(2)}亿`;
  if (abs >= 1_0000) return `${prefix}${(amount / 1_0000).toFixed(2)}万`;
  return `${prefix}${amount.toFixed(2)}`;
}

/** Format a change with sign. */
export function formatChange(value: number, decimals = 2): string {
  if (!Number.isFinite(value)) return '-';
  const sign = value > 0 ? '+' : '';
  return `${sign}${value.toFixed(decimals)}`;
}

/** Format a date with default pattern yyyy-MM-dd. */
export function formatDate(date: Date | string | number, pattern = 'yyyy-MM-dd'): string {
  if (!date) return '-';
  return format(new Date(date), pattern);
}

/** Format a time with default pattern yyyy-MM-dd HH:mm:ss. */
export function formatDateTime(date: Date | string | number): string {
  return formatDate(date, 'yyyy-MM-dd HH:mm:ss');
}

/** Format large numbers with K/M/B suffix. */
export function formatCompact(num: number, decimals = 1): string {
  if (!Number.isFinite(num)) return '-';
  const abs = Math.abs(num);
  if (abs >= 1e9) return `${(num / 1e9).toFixed(decimals)}B`;
  if (abs >= 1e6) return `${(num / 1e6).toFixed(decimals)}M`;
  if (abs >= 1e3) return `${(num / 1e3).toFixed(decimals)}K`;
  return num.toFixed(decimals);
}
