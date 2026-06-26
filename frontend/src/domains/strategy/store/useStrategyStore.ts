/**
 * useStrategyStore — 策略领域业务状态
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 业务状态落 domains/{x}/store/（不放 useGlobalStore）
 *
 * 持久化：localStorage（strategy-ui.v1）
 */

import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

interface StrategyUiState {
  /** 当前选中的策略名 */
  selectedStrategy: string | null;
  /** K 线周期 */
  klineType: string;
  /** 策略参数 */
  params: Record<string, number | string | boolean>;
  /** 初始资金 */
  initialCapital: number;
  /** 当前叠加到 K 线的策略名列表 */
  overlaidStrategies: string[];

  setSelectedStrategy: (strategy: string | null) => void;
  setKlineType: (klineType: string) => void;
  setParams: (params: Record<string, number | string | boolean>) => void;
  updateParam: (name: string, value: number | string | boolean) => void;
  setInitialCapital: (capital: number) => void;
  toggleOverlayStrategy: (name: string) => void;
  isStrategyOverlaid: (name: string) => boolean;
  reset: () => void;
}

// 注意：selectedCode 已删除（股票代码统一由 useGlobalStore.currentSymbol 管理，单一数据源）
const DEFAULTS: Omit<
  StrategyUiState,
  | 'setSelectedStrategy'
  | 'setKlineType'
  | 'setParams'
  | 'updateParam'
  | 'setInitialCapital'
  | 'toggleOverlayStrategy'
  | 'isStrategyOverlaid'
  | 'reset'
> = {
  selectedStrategy: null,
  klineType: 'K_DAY',
  params: {},
  initialCapital: 1_000_000,
  overlaidStrategies: [],
};

export const useStrategyStore = create<StrategyUiState>()(
  persist(
    (set, get) => ({
      ...DEFAULTS,
      setSelectedStrategy: (selectedStrategy) => set({ selectedStrategy }),
      setKlineType: (klineType) => set({ klineType }),
      setParams: (params) => set({ params }),
      updateParam: (name, value) => set((s) => ({ params: { ...s.params, [name]: value } })),
      setInitialCapital: (initialCapital) => set({ initialCapital }),
      toggleOverlayStrategy: (name) =>
        set((s) => {
          const exists = s.overlaidStrategies.includes(name);
          const overlaidStrategies = exists
            ? s.overlaidStrategies.filter((n) => n !== name)
            : [...s.overlaidStrategies, name];
          return { overlaidStrategies };
        }),
      isStrategyOverlaid: (name) => get().overlaidStrategies.includes(name),
      reset: () => set(DEFAULTS),
    }),
    {
      name: 'strategy-ui.v1',
      storage: createJSONStorage(() => localStorage),
    },
  ),
);
