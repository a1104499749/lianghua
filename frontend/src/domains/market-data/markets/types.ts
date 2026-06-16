/**
 * MarketConfig - Per-market configuration interface.
 *
 * Each market (A-share, HK, US) has its own color scheme, trading hours,
 * price precision, and prefix matching rules. Migrated from V2 frontend
 * with zero behavior change.
 */

export interface MarketConfig {
  id: string;
  name: string;
  colors: {
    up: string;
    down: string;
    volumeUp: string;
    volumeDown: string;
    textMain: string;
    textSecondary: string;
    bgColor: string;
    gridColor: string;
  };
  tradingHours: {
    morning: { start: string; end: string };
    afternoon: { start: string; end: string };
  };
  pricePrecision: number;
  priceLimitPercent: number;
  lotSize: number;
  prefixes: string[];
  supportsTimeShare: boolean;
}
