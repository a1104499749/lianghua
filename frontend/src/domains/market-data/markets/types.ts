/**
 * MarketConfig - Per-market configuration interface.
 *
 * v3.9（P1-1）：colors 字段从硬编码 hex 改为 CSS 变量名。
 *   - `direction` 声明市场涨跌色方向（A股红涨绿跌 / HK,US 绿涨红跌）
 *   - `colors` 字段存储 CSS 变量名（如 '--market-up'），图表引擎通过
 *     readCssVar(varName, 默认值) 解析为实际颜色值，实现主题切换
 *   - red-up：up=--market-up（红），down=--market-down（绿）
 *   - green-up：up=--market-down（绿），down=--market-up（红）
 */

export type MarketDirection = 'red-up' | 'green-up';

export interface MarketConfig {
  id: string;
  name: string;
  /** 市场涨跌色方向（red-up=A股红涨绿跌，green-up=HK,US 绿涨红跌） */
  direction: MarketDirection;
  /** CSS 变量名（非 hex 值），图表引擎通过 readCssVar 解析 */
  colors: {
    /** 涨色 CSS 变量名（red-up→--market-up，green-up→--market-down） */
    up: string;
    /** 跌色 CSS 变量名（red-up→--market-down，green-up→--market-up） */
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
