/**
 * A-share market configuration.
 * Red up (涨红), green down (跌绿). Migrated from V2.
 *
 * v3.9（P1-1）：colors 字段从硬编码 hex 改为 CSS 变量名，
 * 图表引擎通过 readCssVar(varName, 默认值) 解析实际颜色值。
 * direction='red-up' → up=--market-up（红），down=--market-down（绿）。
 */
import type { MarketConfig } from './types';

export const AShareConfig: MarketConfig = {
  id: 'ashare',
  name: 'A股',
  direction: 'red-up',
  colors: {
    up: '--market-up',
    down: '--market-down',
    volumeUp: '--market-up',
    volumeDown: '--market-down',
    textMain: '--chart-text',
    textSecondary: '--text-secondary',
    bgColor: '--chart-bg',
    gridColor: '--chart-grid',
  },
  tradingHours: {
    morning: { start: '09:30', end: '11:30' },
    afternoon: { start: '13:00', end: '15:00' },
  },
  pricePrecision: 2,
  priceLimitPercent: 10,
  lotSize: 100,
  prefixes: ['SH.', 'SZ.'],
  supportsTimeShare: true,
};
