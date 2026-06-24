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
 *
 * 19 个指标：
 * - 主图叠加 (7)：MA, EMA, BOLL, VWAP, ENE, EXPMA, SAR
 * - 独立副图 (12)：MACD, RSI, KDJ, ATR, OBV, WR, CCI, DMI, BIAS, TRIX, DMA, ROC
 */
export type IndicatorType =
  | 'MA'
  | 'EMA'
  | 'BOLL'
  | 'VWAP'
  | 'ENE'
  | 'EXPMA'
  | 'SAR'
  | 'MACD'
  | 'RSI'
  | 'KDJ'
  | 'ATR'
  | 'OBV'
  | 'WR'
  | 'CCI'
  | 'DMI'
  | 'BIAS'
  | 'TRIX'
  | 'DMA'
  | 'ROC';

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

  /** 主图高度（含成交量，px） */
  mainPaneHeight: number;
  setMainPaneHeight: (height: number) => void;

  /** 副图高度（每个独立指标副图，px） */
  subPaneHeight: number;
  setSubPaneHeight: (height: number) => void;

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
  // ── 主图叠加指标 (7) ──
  { type: 'MA', params: [5, 10, 20, 60], enabled: true },
  { type: 'EMA', params: [12, 26], enabled: false },
  { type: 'BOLL', params: [20, 2], enabled: false },
  { type: 'VWAP', params: [], enabled: false },
  { type: 'ENE', params: [6, 24, 6], enabled: false },
  { type: 'EXPMA', params: [12, 50], enabled: false },
  { type: 'SAR', params: [0.02, 0.02, 0.2], enabled: false },
  // ── 独立副图指标 (12) ──
  { type: 'MACD', params: [12, 26, 9], enabled: true },
  { type: 'RSI', params: [14], enabled: false },
  { type: 'KDJ', params: [9, 3, 3], enabled: false },
  { type: 'ATR', params: [14], enabled: false },
  { type: 'OBV', params: [], enabled: false },
  { type: 'WR', params: [14], enabled: false },
  { type: 'CCI', params: [14], enabled: false },
  { type: 'DMI', params: [14, 14], enabled: false },
  { type: 'BIAS', params: [6, 12, 24], enabled: false },
  { type: 'TRIX', params: [14, 20], enabled: false },
  { type: 'DMA', params: [10, 50, 10], enabled: false },
  { type: 'ROC', params: [12, 6], enabled: false },
];

/**
 * 所有指标类型的有序列表（与 DEFAULT_INDICATORS 顺序一致）
 * 用于渲染列表等场景，避免订阅完整 indicators 数组导致不必要的重渲染
 */
export const INDICATOR_TYPES: IndicatorType[] = DEFAULT_INDICATORS.map((i) => i.type);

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

      mainPaneHeight: 520, // 400 主图 + 120 成交量
      setMainPaneHeight: (height) => set({ mainPaneHeight: Math.max(200, Math.min(800, height)) }),

      subPaneHeight: 120,
      setSubPaneHeight: (height) => set({ subPaneHeight: Math.max(60, Math.min(300, height)) }),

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
