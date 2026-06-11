/**
 * A-share market configuration.
 * Red up (涨红), green down (跌绿).
 *
 * T01: 基础架构
 * TODO: T02 面板重构后接入渲染层
 */

import type { MarketConfig } from './types';

export const AShareConfig: MarketConfig = {
  id: 'ashare',
  name: 'A股',
  colors: {
    up: '#f85149',
    down: '#3fb950',
    volumeUp: 'rgba(248, 81, 73, 0.6)',
    volumeDown: 'rgba(63, 185, 80, 0.6)',
    textMain: '#e6edf3',
    textSecondary: '#8b949e',
    bgColor: '#0d1117',
    gridColor: '#30363d',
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
