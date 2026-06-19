/**
 * useBacktestStore — 回测领域业务状态
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 业务状态落 domains/{x}/store/（不放 useGlobalStore）
 *
 * 持久化：localStorage（backtest-ui.v1）
 */

import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import type { ExecutionMode } from '../types';

interface BacktestUiState {
  /** 当前股票代码 */
  selectedCode: string | null;
  /** K 线周期 */
  klineType: string;
  /** 初始资金 */
  initialCapital: number;
  /** 成交模式（null 时按 kline_type 自动选择） */
  execution: ExecutionMode | null;
  /** 最近一次回测结果（用于 UI 展示） */
  lastResult: unknown | null;

  setSelectedCode: (code: string | null) => void;
  setKlineType: (klineType: string) => void;
  setInitialCapital: (capital: number) => void;
  setExecution: (mode: ExecutionMode | null) => void;
  setLastResult: (result: unknown | null) => void;
  reset: () => void;
}

const DEFAULTS: Omit<
  BacktestUiState,
  'setSelectedCode' | 'setKlineType' | 'setInitialCapital' | 'setExecution' | 'setLastResult' | 'reset'
> = {
  selectedCode: null,
  klineType: 'K_DAY',
  initialCapital: 1_000_000,
  execution: null,
  lastResult: null,
};

export const useBacktestStore = create<BacktestUiState>()(
  persist(
    (set) => ({
      ...DEFAULTS,
      setSelectedCode: (selectedCode) => set({ selectedCode }),
      setKlineType: (klineType) => set({ klineType }),
      setInitialCapital: (initialCapital) => set({ initialCapital }),
      setExecution: (execution) => set({ execution }),
      setLastResult: (lastResult) => set({ lastResult }),
      reset: () => set(DEFAULTS),
    }),
    {
      name: 'backtest-ui.v1',
      storage: createJSONStorage(() => localStorage),
      // lastResult 不持久化（避免过期数据误导）
      partialize: (s) => ({
        selectedCode: s.selectedCode,
        klineType: s.klineType,
        initialCapital: s.initialCapital,
        execution: s.execution,
      }),
    },
  ),
);
