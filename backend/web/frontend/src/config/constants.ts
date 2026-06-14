/**
 * Application-wide constants.
 * Colors, layout dimensions, API paths, data staleness times,
 * and chart-related configuration.
 */

import type { ChartTypeVariant, OverlayMode } from '@/types/common';

/** Color palette for the dark theme */
export const COLORS = {
  bgPrimary: '#0d1117',
  bgSecondary: '#161b22',
  bgDefault: '#0d1117',
  bgPaper: '#161b22',
  bgCard: '#21262d',
  bgHover: '#1c2129',
  accentPrimary: '#3b82f6',
  accentSecondary: '#8b5cf6',
  colorUp: '#f85149',
  colorDown: '#3fb950',
  textPrimary: '#e6edf3',
  textSecondary: '#8b949e',
  textMuted: '#484f58',
  borderColor: '#30363d',
  marketSH: '#ef5350',
  marketSZ: '#26a69a',
  marketHK: '#42a5f5',
  marketUS: '#ab47bc',
} as const;

/** Layout dimension constants (in pixels) */
export const LAYOUT = {
  headerHeight: 56,
  statusBarHeight: 28,
  leftPanelWidth: 240,
  rightPanelWidth: 320,
} as const;

/** Base URL for API requests (proxied by Vite in dev) */
export const API_BASE_URL = '/api';

/** Stale time (ms) per data category for React Query caching */
export const STALE_TIMES = {
  kline: 30_000,
  indicators: 30_000,
  stockList: 300_000,
  backtest: 60_000,
  alerts: 10_000,
  stats: 60_000,
  risk: 300_000,
  factors: 120_000,
  finance: 300_000,
  trades: 30_000,
  announcement: 300_000,
} as const;

/** Human-readable labels for chart display types */
export const CHART_TYPE_LABELS: Record<ChartTypeVariant, string> = {
  candlestick: 'K线',
  line: '折线图',
  heikin_ashi: 'Heikin-Ashi',
  hollow_candle: '空心蜡烛',
  ohlc_bar: 'OHLC美国线',
  area: '面积图',
  timeshare: '分时图',
};

/** P2: Extended chart type labels for selector UI */
export const CHART_TYPE_EXTENDED_LABELS: Record<ChartTypeVariant, string> = {
  candlestick: 'K线',
  line: '折线图',
  heikin_ashi: 'Heikin-Ashi',
  hollow_candle: '空心蜡烛',
  ohlc_bar: 'OHLC美国线',
  area: '面积图',
  timeshare: '分时图',
};

/** P2: Default market color schemes (A-share up=red, down=green) */
export const DEFAULT_MARKET_COLORS = {
  up: '#f85149',
  down: '#3fb950',
  volumeUp: 'rgba(248, 81, 73, 0.6)',
  volumeDown: 'rgba(63, 185, 80, 0.6)',
  textMain: '#e6edf3',
  textSecondary: '#8b949e',
  bgColor: '#0d1117',
  gridColor: '#30363d',
} as const;

/** Color palette for overlay stock comparison lines */
export const OVERLAY_COLOR_PALETTE: string[] = [
  '#f97316',
  '#8b5cf6',
  '#06b6d4',
  '#ec4899',
  '#14b8a6',
];

/** Available overlay comparison modes with labels */
export const OVERLAY_MODES: { value: OverlayMode; label: string }[] = [
  { value: 'absolute', label: '绝对价格' },
  { value: 'normalized', label: '归一化' },
  { value: 'percent', label: '涨跌幅' },
];
