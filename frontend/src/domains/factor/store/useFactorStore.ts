/**
 * useFactorStore — 因子领域业务状态
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 业务状态落 domains/{x}/store/（不放 useGlobalStore）
 *
 * 持久化：localStorage（factor-ui.v1）
 */

import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

interface FactorUiState {
  /** 当前选中的因子名 */
  selectedFactor: string | null;
  /** 当前评价的股票代码 */
  selectedCode: string | null;
  /** K 线周期 */
  klineType: string;
  /** 向前收益天数 */
  forwardDays: number;
  /** 是否包含衰减分析 */
  includeDecay: boolean;

  setSelectedFactor: (factor: string | null) => void;
  setSelectedCode: (code: string | null) => void;
  setKlineType: (klineType: string) => void;
  setForwardDays: (days: number) => void;
  setIncludeDecay: (include: boolean) => void;
  /** 重置为默认值 */
  reset: () => void;
}

const DEFAULTS: Omit<
  FactorUiState,
  'setSelectedFactor' | 'setSelectedCode' | 'setKlineType' | 'setForwardDays' | 'setIncludeDecay' | 'reset'
> = {
  selectedFactor: null,
  selectedCode: null,
  klineType: 'K_DAY',
  forwardDays: 5,
  includeDecay: true,
};

export const useFactorStore = create<FactorUiState>()(
  persist(
    (set) => ({
      ...DEFAULTS,
      setSelectedFactor: (selectedFactor) => set({ selectedFactor }),
      setSelectedCode: (selectedCode) => set({ selectedCode }),
      setKlineType: (klineType) => set({ klineType }),
      setForwardDays: (forwardDays) => set({ forwardDays }),
      setIncludeDecay: (includeDecay) => set({ includeDecay }),
      reset: () => set(DEFAULTS),
    }),
    {
      name: 'factor-ui.v1',
      storage: createJSONStorage(() => localStorage),
    },
  ),
);
