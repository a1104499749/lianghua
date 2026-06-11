/**
 * Formatting utilities for numbers, percentages, volumes, money, and dates.
 * Uses Chinese conventions (亿/万) for large number display.
 */

import { format } from 'date-fns';

/**
 * Format a number to fixed decimal places.
 * @param num - The number to format
 * @param decimals - Decimal places (default 2)
 */
export function formatNumber(num: number, decimals = 2): string {
  if (!isFinite(num)) return '-';
  return num.toFixed(decimals);
}

/**
 * Format a decimal ratio as a percentage string (e.g. 0.0523 → "5.23%").
 * @param num - Decimal ratio (0.1 = 10%)
 */
export function formatPercent(num: number): string {
  if (!isFinite(num)) return '-';
  return `${(num * 100).toFixed(2)}%`;
}

/**
 * Format trading volume with Chinese unit suffixes.
 * ≥ 1亿 → "X.XX亿", ≥ 1万 → "X.XX万", else plain number.
 */
export function formatVolume(volume: number): string {
  if (!isFinite(volume)) return '-';
  if (volume >= 1_0000_0000) {
    return `${(volume / 1_0000_0000).toFixed(2)}亿`;
  }
  if (volume >= 1_0000) {
    return `${(volume / 1_0000).toFixed(2)}万`;
  }
  return volume.toLocaleString('zh-CN');
}

/**
 * Format monetary amount with Chinese unit suffixes (万亿/亿/万).
 * Handles negative values correctly.
 */
export function formatMoney(amount: number): string {
  if (!isFinite(amount)) return '-';
  const abs = Math.abs(amount);
  const sign = amount < 0 ? '-' : '';
  if (abs >= 1_0000_0000_0000) {
    return `${sign}${(abs / 1_0000_0000_0000).toFixed(2)}万亿`;
  }
  if (abs >= 1_0000_0000) {
    return `${sign}${(abs / 1_0000_0000).toFixed(2)}亿`;
  }
  if (abs >= 1_0000) {
    return `${sign}${(abs / 1_0000).toFixed(2)}万`;
  }
  return `${sign}${abs.toFixed(2)}`;
}

/**
 * Format a date string or Date object to yyyy-MM-dd.
 */
export function formatDate(
  date: string | Date,
  pattern = 'yyyy-MM-dd',
): string {
  return format(new Date(date), pattern);
}

/**
 * Format a date string or Date object to yyyy-MM-dd HH:mm:ss.
 */
export function formatDateTime(date: string | Date): string {
  return format(new Date(date), 'yyyy-MM-dd HH:mm:ss');
}

/**
 * Format price change with + or - sign (e.g. +1.23 or -0.45).
 */
export function formatPriceChange(change: number): string {
  if (!isFinite(change)) return '-';
  const sign = change >= 0 ? '+' : '';
  return `${sign}${change.toFixed(2)}`;
}

/**
 * Format a compact number for chart axes (1000 → "1K", 1000000 → "1M").
 */
export function formatCompact(num: number): string {
  if (!isFinite(num)) return '-';
  if (Math.abs(num) >= 1_000_000_000) {
    return `${(num / 1_000_000_000).toFixed(1)}B`;
  }
  if (Math.abs(num) >= 1_000_000) {
    return `${(num / 1_000_000).toFixed(1)}M`;
  }
  if (Math.abs(num) >= 1_000) {
    return `${(num / 1_000).toFixed(1)}K`;
  }
  return num.toFixed(1);
}
