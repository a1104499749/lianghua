/**
 * useKLineDataStore — K 线业务状态（market-data 领域专属）
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §5.4
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.3
 *
 * 与 useKLineLayoutStore 的区别：
 *   - useKLineLayoutStore（shared/）：UI 状态（折叠/高度/markerFilters），8 领域共享
 *   - 本 store（domains/market-data/）：业务状态（symbol/period/adjustment/indicators）
 *
 * 不持久化（业务状态由路由/URL State 控制）。
 */

import { create } from 'zustand';
import { devtools } from 'zustand/middleware';
import type { ChartTypeVariant } from '../types/ChartTypeVariant';
import type { KLinePeriod } from '../types/KLinePeriod';

/**
 * 复权类型（对齐后端 v2 AdjustmentType）
 */
export type AdjustmentType = 'NONE' | 'QFQ' | 'HFQ';

/**
 * 副图指标类型
 */
export type IndicatorType = 'MA' | 'BOLL' | 'SAR' | 'VWAP' | 'MACD' | 'RSI' | 'KDJ' | 'ATR';

/**
 * 副图指标配置
 */
export interface IndicatorConfig {
  type: IndicatorType;
  params: number[];
  enabled: boolean;
}

interface KLineDataState {
  /** 当前股票代码（与 useGlobalStore.currentSymbol 同步） */
  currentSymbol: string;
  setCurrentSymbol: (symbol: string) => void;

  /** 当前周期 */
  currentPeriod: KLinePeriod;
  setCurrentPeriod: (period: KLinePeriod) => void;

  /** 复权类型 */
  adjustment: AdjustmentType;
  setAdjustment: (adj: AdjustmentType) => void;

  /** 返回条数（默认 240） */
  count: number;
  setCount: (count: number) => void;

  /** 主图图表类型 */
  chartType: ChartTypeVariant;
  setChartType: (chartType: ChartTypeVariant) => void;

  /** 十字光标 Magnet 模式 */
  crosshairMagnet: boolean;
  setCrosshairMagnet: (enabled: boolean) => void;

  /** 是否显示网格 */
  showGrid: boolean;
  setShowGrid: (enabled: boolean) => void;

  /** 是否显示成交量 */
  showVolume: boolean;
  setShowVolume: (enabled: boolean) => void;

  /** 副图指标列表 */
  indicators: IndicatorConfig[];
  toggleIndicator: (type: IndicatorType) => void;
  updateIndicatorParams: (type: IndicatorType, params: number[]) => void;
  isIndicatorEnabled: (type: IndicatorType) => boolean;
}

/**
 * 默认副图指标
 */
const DEFAULT_INDICATORS: IndicatorConfig[] = [
  { type: 'MA', params: [5, 10, 20, 60], enabled: true },
  { type: 'MACD', params: [12, 26, 9], enabled: true },
  { type: 'RSI', params: [14], enabled: false },
  { type: 'KDJ', params: [9, 3, 3], enabled: false },
  { type: 'BOLL', params: [20, 2], enabled: false },
  { type: 'SAR', params: [0.02, 0.02, 0.2], enabled: false },
  { type: 'VWAP', params: [], enabled: false },
  { type: 'ATR', params: [14], enabled: false },
];

export const useKLineDataStore = create<KLineDataState>()(
  devtools(
    (set, get) => ({
      currentSymbol: 'SZ.000725',
      setCurrentSymbol: (currentSymbol) => set({ currentSymbol }),

      currentPeriod: 'K_DAY',
      setCurrentPeriod: (currentPeriod) => set({ currentPeriod }),

      adjustment: 'QFQ',
      setAdjustment: (adjustment) => set({ adjustment }),

      count: 240,
      setCount: (count) => set({ count: Math.max(0, Math.min(2000, count)) }),

      chartType: 'candlestick',
      setChartType: (chartType) => set({ chartType }),

      crosshairMagnet: true,
      setCrosshairMagnet: (crosshairMagnet) => set({ crosshairMagnet }),

      showGrid: true,
      setShowGrid: (showGrid) => set({ showGrid }),

      showVolume: true,
      setShowVolume: (showVolume) => set({ showVolume }),

      indicators: DEFAULT_INDICATORS,
      toggleIndicator: (type) =>
        set((s) => ({
          indicators: s.indicators.map((i) => (i.type === type ? { ...i, enabled: !i.enabled } : i)),
        })),
      updateIndicatorParams: (type, params) =>
        set((s) => ({
          indicators: s.indicators.map((i) => (i.type === type ? { ...i, params } : i)),
        })),
      isIndicatorEnabled: (type) => get().indicators.find((i) => i.type === type)?.enabled ?? false,
    }),
    { name: 'KLineDataStore-v3' },
  ),
);
