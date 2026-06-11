/**
 * MarketConfig — Per-market configuration interface.
 *
 * Each market (A-share, HK, US) has its own color scheme, trading hours,
 * price precision, and prefix matching rules.
 *
 * T01: 基础架构
 * TODO: T02 面板重构后接入渲染层
 */

export interface MarketConfig {
  /** Market identifier (e.g. "ashare", "hkstock", "usstock") */
  id: string;

  /** Human-readable market name */
  name: string;

  /** Color scheme — up/down meanings differ between markets */
  colors: {
    /** Color for price rising (A股=red, 美股=green) */
    up: string;
    /** Color for price falling (A股=green, 美股=red) */
    down: string;
    /** Volume bar color for up candles */
    volumeUp: string;
    /** Volume bar color for down candles */
    volumeDown: string;
    /** Main text color from market theme */
    textMain: string;
    /** Secondary text color */
    textSecondary: string;
    /** Chart background color */
    bgColor: string;
    /** Grid line color */
    gridColor: string;
  };

  /** Trading session hours */
  tradingHours: {
    morning: { start: string; end: string };   // e.g. "09:30"-"11:30"
    afternoon: { start: string; end: string };  // e.g. "13:00"-"15:00"
  };

  /** Number of decimal places for price display */
  pricePrecision: number;

  /** Price limit percentage (e.g. 10 for A-share ±10%, 0 = no limit) */
  priceLimitPercent: number;

  /** Standard lot size (A=100, HK varies, US=1) */
  lotSize: number;

  /** Stock code prefixes that map to this market config */
  prefixes: string[];

  /** Whether intraday time-share chart is available */
  supportsTimeShare: boolean;
}
