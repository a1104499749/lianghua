/**
 * 全局常量
 * - 颜色板（MUI 主题使用）
 * - 布局尺寸
 * - API/WS 路径
 * - 数据新鲜度时间
 * - 图表配置
 */

import type { ChartTypeVariant, OverlayMode } from '@shared/types/common';

// ===== 颜色（深色主题）=====

export const COLORS = {
  bgPrimary: '#0d1117',
  bgSecondary: '#161b22',
  bgDefault: '#0d1117',
  bgPaper: '#161b22',
  bgCard: '#21262d',
  bgHover: '#1c2129',
  accentPrimary: '#3b82f6',
  accentSecondary: '#8b5cf6',
  // A 股习惯: 红涨绿跌（与美股相反）
  colorUp: '#f85149',
  colorDown: '#3fb950',
  textPrimary: '#e6edf3',
  textSecondary: '#8b949e',
  textMuted: '#484f58',
  borderColor: '#30363d',
  // 市场色
  marketSH: '#ef5350',
  marketSZ: '#26a69a',
  marketHK: '#42a5f5',
  marketUS: '#ab47bc',
} as const;

// ===== 布局尺寸（px）=====

export const LAYOUT = {
  headerHeight: 56,
  statusBarHeight: 28,
  leftPanelWidth: 240,
  rightPanelWidth: 320,
  sidebarCollapsedWidth: 60,
} as const;

// ===== API/WS 路径 =====

export const API_BASE_URL = '/api';
export const WS_URL = '/ws';

// Vite dev proxy 转发的后端（start.py 默认 5023）
export const BACKEND_DEV_URL = 'http://127.0.0.1:5023';

// ===== 数据新鲜度 =====

export const STALENESS = {
  /** K线数据: 收盘后 1 小时内视为新鲜 */
  kline: 60 * 60 * 1000,
  /** 因子值: 1 天 */
  factor: 24 * 60 * 60 * 1000,
  /** 实时行情: 5 秒（需要 WS 配合） */
  quote: 5_000,
  /** 回测结果: 永久（不主动过期） */
  backtest: Infinity,
} as const;

// ===== 图表 =====

export const CHART_DEFAULTS: Record<
  ChartTypeVariant,
  {
    height: number;
    showOverlay: OverlayMode;
    showGrid: boolean;
  }
> = {
  kline: { height: 480, showOverlay: 'hover', showGrid: true },
  'equity-curve': { height: 320, showOverlay: 'always', showGrid: true },
  drawdown: { height: 200, showOverlay: 'always', showGrid: true },
  'factor-distribution': { height: 280, showOverlay: 'hover', showGrid: true },
  correlation: { height: 600, showOverlay: 'never', showGrid: false },
};

// ===== 性能 =====

export const DEBOUNCE_DELAYS = {
  search: 300,
  resize: 100,
  scroll: 16,
} as const;

export const PAGE_SIZES = [10, 20, 50, 100] as const;
