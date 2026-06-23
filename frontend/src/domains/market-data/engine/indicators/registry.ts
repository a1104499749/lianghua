/**
 * Indicator Registry — central catalog of all 19 technical indicators.
 *
 * Each indicator is registered with:
 *   - id:          Unique uppercase identifier (e.g. 'MA', 'MACD')
 *   - name:        Chinese display name
 *   - category:    'overlay' (drawn on main chart) or 'independent' (separate pane)
 *   - defaultParams: Default parameter values
 *   - seriesConfig:  Output series metadata (key, label, color, type)
 *   - calc:        Calculation function reference
 *
 * Usage:
 *   import { IndicatorRegistry } from './registry';
 *   const def = IndicatorRegistry.get('MACD');
 *   const data = def?.calc(bars, def.defaultParams);
 */

import type { IndicatorDefinition, KLineBar } from './types';
import { calcMA } from './ma';
import { calcEMA } from './ema';
import { calcBOLL } from './boll';
import { calcVWAP } from './vwap';
import { calcENE } from './ene';
import { calcEXPMA } from './expma';
import { calcSAR } from './sar';
import { calcMACD } from './macd';
import { calcRSI } from './rsi';
import { calcKDJ } from './kdj';
import { calcATR } from './atr';
import { calcOBV } from './obv';
import { calcWR } from './wr';
import { calcCCI } from './cci';
import { calcDMI } from './dmi';
import { calcBIAS } from './bias';
import { calcTRIX } from './trix';
import { calcDMA } from './dma';
import { calcROC } from './roc';

/**
 * The global indicator registry — a Map keyed by indicator ID.
 *
 * Initialized at module load time with all 19 indicators.
 * Use `IndicatorRegistry.get(id)` to look up by ID.
 */
export const IndicatorRegistry: Map<string, IndicatorDefinition> = new Map();

// ─── Register overlay indicators (7) ───────────────────────────────────────

IndicatorRegistry.set('MA', {
  id: 'MA',
  name: '移动平均线',
  category: 'overlay',
  defaultParams: [5, 10, 20, 60],
  seriesConfig: [
    { key: 'ma5', label: 'MA5', color: '#f59e0b' },
    { key: 'ma10', label: 'MA10', color: '#3b82f6' },
    { key: 'ma20', label: 'MA20', color: '#a855f7' },
    { key: 'ma60', label: 'MA60', color: '#ec4899' },
  ],
  calc: calcMA,
});

IndicatorRegistry.set('EMA', {
  id: 'EMA',
  name: '指数移动平均',
  category: 'overlay',
  defaultParams: [12, 26],
  seriesConfig: [
    { key: 'ema12', label: 'EMA12', color: '#f59e0b' },
    { key: 'ema26', label: 'EMA26', color: '#3b82f6' },
  ],
  calc: calcEMA,
});

IndicatorRegistry.set('BOLL', {
  id: 'BOLL',
  name: '布林带',
  category: 'overlay',
  defaultParams: [20, 2],
  seriesConfig: [
    { key: 'upper', label: '上轨', color: '#ef4444' },
    { key: 'middle', label: '中轨', color: '#3b82f6' },
    { key: 'lower', label: '下轨', color: '#22c55e' },
  ],
  calc: calcBOLL,
});

IndicatorRegistry.set('VWAP', {
  id: 'VWAP',
  name: '成交量加权平均价',
  category: 'overlay',
  defaultParams: [],
  seriesConfig: [{ key: 'value', label: 'VWAP', color: '#a855f7' }],
  calc: (bars: KLineBar[]) => calcVWAP(bars),
});

IndicatorRegistry.set('ENE', {
  id: 'ENE',
  name: '轨道线',
  category: 'overlay',
  defaultParams: [6, 24, 6],
  seriesConfig: [
    { key: 'upper', label: '上轨', color: '#ef4444' },
    { key: 'middle', label: '中轨', color: '#3b82f6' },
    { key: 'lower', label: '下轨', color: '#22c55e' },
  ],
  calc: calcENE,
});

IndicatorRegistry.set('EXPMA', {
  id: 'EXPMA',
  name: '指数平均线',
  category: 'overlay',
  defaultParams: [12, 50],
  seriesConfig: [
    { key: 'expma12', label: 'EXPMA12', color: '#f59e0b' },
    { key: 'expma50', label: 'EXPMA50', color: '#3b82f6' },
  ],
  calc: calcEXPMA,
});

IndicatorRegistry.set('SAR', {
  id: 'SAR',
  name: '抛物线转向',
  category: 'overlay',
  defaultParams: [0.02, 0.2],
  seriesConfig: [{ key: 'value', label: 'SAR', color: '#06b6d4' }],
  calc: calcSAR,
});

// ─── Register independent indicators (12) ──────────────────────────────────

IndicatorRegistry.set('MACD', {
  id: 'MACD',
  name: '指数平滑异同移动平均线',
  category: 'independent',
  defaultParams: [12, 26, 9],
  seriesConfig: [
    { key: 'dif', label: 'DIF', color: '#f59e0b' },
    { key: 'dea', label: 'DEA', color: '#3b82f6' },
    { key: 'histogram', label: 'MACD柱', color: '#ef4444', type: 'histogram' },
  ],
  calc: calcMACD,
});

IndicatorRegistry.set('RSI', {
  id: 'RSI',
  name: '相对强弱指标',
  category: 'independent',
  defaultParams: [14],
  seriesConfig: [{ key: 'value', label: 'RSI', color: '#a855f7' }],
  calc: calcRSI,
});

IndicatorRegistry.set('KDJ', {
  id: 'KDJ',
  name: '随机指标',
  category: 'independent',
  defaultParams: [9, 3, 3],
  seriesConfig: [
    { key: 'k', label: 'K', color: '#f59e0b' },
    { key: 'd', label: 'D', color: '#3b82f6' },
    { key: 'j', label: 'J', color: '#ec4899' },
  ],
  calc: calcKDJ,
});

IndicatorRegistry.set('ATR', {
  id: 'ATR',
  name: '平均真实波幅',
  category: 'independent',
  defaultParams: [14],
  seriesConfig: [{ key: 'value', label: 'ATR', color: '#06b6d4' }],
  calc: calcATR,
});

IndicatorRegistry.set('OBV', {
  id: 'OBV',
  name: '能量潮',
  category: 'independent',
  defaultParams: [],
  seriesConfig: [{ key: 'value', label: 'OBV', color: '#8b5cf6' }],
  calc: (bars: KLineBar[]) => calcOBV(bars),
});

IndicatorRegistry.set('WR', {
  id: 'WR',
  name: '威廉指标',
  category: 'independent',
  defaultParams: [14],
  seriesConfig: [{ key: 'value', label: 'WR', color: '#f97316' }],
  calc: calcWR,
});

IndicatorRegistry.set('CCI', {
  id: 'CCI',
  name: '顺势指标',
  category: 'independent',
  defaultParams: [14],
  seriesConfig: [{ key: 'value', label: 'CCI', color: '#14b8a6' }],
  calc: calcCCI,
});

IndicatorRegistry.set('DMI', {
  id: 'DMI',
  name: '动向指标',
  category: 'independent',
  defaultParams: [14, 14],
  seriesConfig: [
    { key: 'pdi', label: '+DI', color: '#22c55e' },
    { key: 'mdi', label: '-DI', color: '#ef4444' },
    { key: 'adx', label: 'ADX', color: '#3b82f6' },
    { key: 'adxr', label: 'ADXR', color: '#f59e0b' },
  ],
  calc: calcDMI,
});

IndicatorRegistry.set('BIAS', {
  id: 'BIAS',
  name: '乖离率',
  category: 'independent',
  defaultParams: [6, 12, 24],
  seriesConfig: [
    { key: 'bias6', label: 'BIAS6', color: '#f59e0b' },
    { key: 'bias12', label: 'BIAS12', color: '#3b82f6' },
    { key: 'bias24', label: 'BIAS24', color: '#a855f7' },
  ],
  calc: calcBIAS,
});

IndicatorRegistry.set('TRIX', {
  id: 'TRIX',
  name: '三重指数平滑',
  category: 'independent',
  defaultParams: [14, 20],
  seriesConfig: [
    { key: 'trix', label: 'TRIX', color: '#3b82f6' },
    { key: 'trma', label: 'TRMA', color: '#f59e0b' },
  ],
  calc: calcTRIX,
});

IndicatorRegistry.set('DMA', {
  id: 'DMA',
  name: '平均线差',
  category: 'independent',
  defaultParams: [10, 50, 10],
  seriesConfig: [
    { key: 'dma', label: 'DMA', color: '#3b82f6' },
    { key: 'ama', label: 'AMA', color: '#f59e0b' },
  ],
  calc: calcDMA,
});

IndicatorRegistry.set('ROC', {
  id: 'ROC',
  name: '变动率指标',
  category: 'independent',
  defaultParams: [12, 6],
  seriesConfig: [
    { key: 'roc', label: 'ROC', color: '#3b82f6' },
    { key: 'rocma', label: 'ROCMA', color: '#f59e0b' },
  ],
  calc: calcROC,
});
