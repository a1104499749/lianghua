/**
 * useMonitorStore — 监控领域业务状态
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 业务状态落 domains/{x}/store/（不放 useGlobalStore）
 *
 * 持久化：localStorage（monitor-ui.v1）
 */

import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

interface MonitorUiState {
  /** 日志返回条数 */
  logLimit: number;
  /** 仅显示未读告警 */
  onlyUnread: boolean;
  /** 已读告警 ID 集合 */
  readLogIds: string[];

  setLogLimit: (limit: number) => void;
  setOnlyUnread: (only: boolean) => void;
  markAsRead: (logId: string) => void;
  markAllAsRead: (logIds: string[]) => void;
  clearRead: () => void;
  reset: () => void;
}

// 注意：filterCode 已删除（股票代码统一由 useGlobalStore.currentSymbol 管理，单一数据源）
const DEFAULTS: Omit<
  MonitorUiState,
  'setLogLimit' | 'setOnlyUnread' | 'markAsRead' | 'markAllAsRead' | 'clearRead' | 'reset'
> = {
  logLimit: 100,
  onlyUnread: false,
  readLogIds: [],
};

export const useMonitorStore = create<MonitorUiState>()(
  persist(
    (set) => ({
      ...DEFAULTS,
      setLogLimit: (logLimit) => set({ logLimit }),
      setOnlyUnread: (onlyUnread) => set({ onlyUnread }),
      markAsRead: (logId) => set((s) => (s.readLogIds.includes(logId) ? s : { readLogIds: [...s.readLogIds, logId] })),
      markAllAsRead: (logIds) =>
        set((s) => {
          const merged = new Set([...s.readLogIds, ...logIds]);
          return { readLogIds: [...merged] };
        }),
      clearRead: () => set({ readLogIds: [] }),
      reset: () => set(DEFAULTS),
    }),
    {
      name: 'monitor-ui.v1',
      storage: createJSONStorage(() => localStorage),
    },
  ),
);
