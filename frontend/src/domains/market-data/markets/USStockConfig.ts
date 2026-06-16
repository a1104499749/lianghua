/**
 * US stock market configuration. Green up, red down.
 */
import type { MarketConfig } from './types';

export const USStockConfig: MarketConfig = {
  id: 'usstock',
  name: '美股',
  colors: {
    up: '#22c55e',
    down: '#ef4444',
    volumeUp: 'rgba(34, 197, 94, 0.6)',
    volumeDown: 'rgba(239, 68, 68, 0.6)',
    textMain: '#e6edf3',
    textSecondary: '#8b949e',
    bgColor: '#0d1117',
    gridColor: '#30363d',
  },
  tradingHours: {
    morning: { start: '09:30', end: '12:00' },
    afternoon: { start: '13:00', end: '16:00' },
  },
  pricePrecision: 2,
  priceLimitPercent: 0,
  lotSize: 1,
  prefixes: ['US.'],
  supportsTimeShare: false,
};
