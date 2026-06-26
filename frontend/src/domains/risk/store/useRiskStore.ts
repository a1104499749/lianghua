/**
 * useRiskStore — 风险领域业务状态
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 业务状态落 domains/{x}/store/（不放 useGlobalStore）
 *
 * 持久化：localStorage（risk-ui.v1）
 */

import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

interface RiskUiState {
  /** 当前价格 */
  currentPrice: number;
  /** 拟交易股数 */
  pendingShares: number;
  /** 最近一次风控检查结果（用于 UI 展示） */
  lastCheckResult: unknown | null;

  setCurrentPrice: (price: number) => void;
  setPendingShares: (shares: number) => void;
  setLastCheckResult: (result: unknown | null) => void;
  reset: () => void;
}

// 注意：selectedCode 已删除（股票代码统一由 useGlobalStore.currentSymbol 管理，单一数据源）
const DEFAULTS: Omit<
  RiskUiState,
  'setCurrentPrice' | 'setPendingShares' | 'setLastCheckResult' | 'reset'
> = {
  currentPrice: 0,
  pendingShares: 0,
  lastCheckResult: null,
};

export const useRiskStore = create<RiskUiState>()(
  persist(
    (set) => ({
      ...DEFAULTS,
      setCurrentPrice: (currentPrice) => set({ currentPrice }),
      setPendingShares: (pendingShares) => set({ pendingShares }),
      setLastCheckResult: (lastCheckResult) => set({ lastCheckResult }),
      reset: () => set(DEFAULTS),
    }),
    {
      name: 'risk-ui.v1',
      storage: createJSONStorage(() => localStorage),
      // lastCheckResult 不持久化
      partialize: (s) => ({
        currentPrice: s.currentPrice,
        pendingShares: s.pendingShares,
      }),
    },
  ),
);
