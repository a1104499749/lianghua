/**
 * US stock market configuration. Green up, red down.
 *
 * v3.9（P1-1）：colors 字段从硬编码 hex 改为 CSS 变量名，
 * 图表引擎通过 readCssVar(varName, 默认值) 解析实际颜色值。
 * direction='green-up' → up=--market-down（绿），down=--market-up（红）。
 * supportsTimeShare=true（与 A股/HK 一致，K线面板可切换分时图）
 */
import type { MarketConfig } from './types';

export const USStockConfig: MarketConfig = {
  id: 'usstock',
  name: '美股',
  direction: 'green-up',
  colors: {
    up: '--market-down',
    down: '--market-up',
    volumeUp: '--market-down',
    volumeDown: '--market-up',
    textMain: '--chart-text',
    textSecondary: '--text-secondary',
    bgColor: '--chart-bg',
    gridColor: '--chart-grid',
  },
  tradingHours: {
    morning: { start: '09:30', end: '12:00' },
    afternoon: { start: '13:00', end: '16:00' },
  },
  pricePrecision: 2,
  priceLimitPercent: 0,
  lotSize: 1,
  prefixes: ['US.'],
  supportsTimeShare: true,
};
