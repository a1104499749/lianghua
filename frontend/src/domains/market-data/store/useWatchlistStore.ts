/**
 * useWatchlistStore — 市场数据领域本地状态 (Zustand)
 *
 * 依据 docs/ui/06_UI设计方案_Quant_Terminal_Pro.md §5.1
 *   - 自选股列表 + 当前选中
 *   - 持久化到 localStorage (watchlist.v1)
 *
 * 不存服务端状态（用 React Query）。本 store 只存"用户视角"的 UI 状态。
 */
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

export interface WatchlistItem {
  code: string;
  name: string;
  market: 'ashare' | 'hkstock' | 'usstock';
  addedAt: number;
}

interface WatchlistState {
  items: WatchlistItem[];
  selectedCode: string | null;

  addItem: (item: Omit<WatchlistItem, 'addedAt'>) => void;
  removeItem: (code: string) => void;
  selectCode: (code: string | null) => void;
  clear: () => void;
  hasItem: (code: string) => boolean;
}

const DEFAULT_ITEMS: WatchlistItem[] = [
  { code: 'SZ.000725', name: '京东方A', market: 'ashare', addedAt: Date.now() },
  { code: 'SH.600000', name: '浦发银行', market: 'ashare', addedAt: Date.now() + 1 },
  { code: 'SH.600519', name: '贵州茅台', market: 'ashare', addedAt: Date.now() + 2 },
  { code: 'SZ.000001', name: '平安银行', market: 'ashare', addedAt: Date.now() + 3 },
  { code: 'SZ.300750', name: '宁德时代', market: 'ashare', addedAt: Date.now() + 4 },
  { code: 'HK.00700', name: '腾讯控股', market: 'hkstock', addedAt: Date.now() + 5 },
];

export const useWatchlistStore = create<WatchlistState>()(
  persist(
    (set, get) => ({
      items: DEFAULT_ITEMS,
      selectedCode: DEFAULT_ITEMS[0]?.code ?? null,

      addItem: (item) =>
        set((s) => {
          if (s.items.some((i) => i.code === item.code)) return s;
          return {
            items: [...s.items, { ...item, addedAt: Date.now() }],
            selectedCode: s.selectedCode ?? item.code,
          };
        }),

      removeItem: (code) =>
        set((s) => {
          const items = s.items.filter((i) => i.code !== code);
          const selectedCode = s.selectedCode === code ? (items[0]?.code ?? null) : s.selectedCode;
          return { items, selectedCode };
        }),

      selectCode: (code) => set({ selectedCode: code }),

      clear: () => set({ items: [], selectedCode: null }),

      hasItem: (code) => get().items.some((i) => i.code === code),
    }),
    {
      name: 'watchlist.v1',
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({ items: s.items, selectedCode: s.selectedCode }),
    },
  ),
);
