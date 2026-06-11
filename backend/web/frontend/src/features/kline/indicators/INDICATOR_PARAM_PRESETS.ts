/**
 * INDICATOR_PARAM_PRESETS — Built-in preset indicator configurations.
 *
 * Each preset defines a complete set of indicator parameters for one-click
 * application. Users can save custom presets via IndicatorPresetManager.
 *
 * T03: 指标交互增强 — Popover + 预设方案
 * TODO: T05 集成测试
 */

export interface IndicatorPreset {
  id: string;
  name: string;
  builtin: boolean;
  indicators: Record<string, Record<string, number>>;
}

export const INDICATOR_PARAM_PRESETS: IndicatorPreset[] = [
  {
    id: 'classic',
    name: '经典组合',
    builtin: true,
    indicators: {
      MA: { period: 5, period2: 10, period3: 20, period4: 60 },
      MACD: { fast: 12, slow: 26, signal: 9 },
      RSI: { period: 14 },
      KDJ: { k: 9, d: 3, j: 3 },
    },
  },
  {
    id: 'short_term',
    name: '短线组合',
    builtin: true,
    indicators: {
      MA: { period: 5, period2: 13, period3: 34 },
      MACD: { fast: 6, slow: 13, signal: 5 },
      RSI: { period: 6 },
      KDJ: { k: 5, d: 3, j: 3 },
    },
  },
  {
    id: 'long_term',
    name: '中长线组合',
    builtin: true,
    indicators: {
      MA: { period: 10, period2: 30, period3: 60, period4: 120 },
      MACD: { fast: 24, slow: 52, signal: 18 },
      RSI: { period: 24 },
    },
  },
];
