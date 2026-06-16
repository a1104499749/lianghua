/**
 * usePortfolioGroupStore — 组合分组管理（多组合）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §4.2
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.5
 *
 * 功能：
 *   - 用户可创建多个组合（如"科技股组合"/"金融股组合"）
 *   - 每个组合独立管理股票列表
 *   - 可切换当前激活组合
 *   - 自选股 = 当前激活组合的股票 + 持仓股（自动合并）
 *
 * 持久化：localStorage（portfolio-groups.v1）
 */

import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

/** 组合中的股票项 */
export interface GroupStock {
  code: string;
  name: string;
  market: 'ashare' | 'hkstock' | 'usstock';
  addedAt: number;
}

/** 组合定义 */
export interface PortfolioGroup {
  id: string;
  name: string;
  description?: string;
  stocks: GroupStock[];
  createdAt: number;
  updatedAt: number;
}

interface PortfolioGroupState {
  /** 所有组合 */
  groups: PortfolioGroup[];
  /** 当前激活组合 ID */
  activeGroupId: string | null;

  /** 创建组合 */
  createGroup: (name: string, description?: string) => string;
  /** 更新组合 */
  updateGroup: (id: string, patch: Partial<Pick<PortfolioGroup, 'name' | 'description'>>) => void;
  /** 删除组合 */
  deleteGroup: (id: string) => void;
  /** 设置当前激活组合 */
  setActiveGroup: (id: string | null) => void;

  /** 向组合添加股票 */
  addStock: (groupId: string, stock: Omit<GroupStock, 'addedAt'>) => void;
  /** 从组合移除股票 */
  removeStock: (groupId: string, code: string) => void;
  /** 检查股票是否在组合中 */
  hasStock: (groupId: string, code: string) => boolean;

  /** 获取当前激活组合 */
  getActiveGroup: () => PortfolioGroup | null;
  /** 获取当前激活组合的股票列表 */
  getActiveStocks: () => GroupStock[];
}

/** 生成唯一 ID */
function genId(): string {
  return `pg_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
}

/** 默认组合：科技股组合（含 000725 京东方A） */
const DEFAULT_GROUPS: PortfolioGroup[] = [
  {
    id: 'pg_default_tech',
    name: '科技股组合',
    description: '科技板块核心标的',
    stocks: [
      { code: 'SZ.000725', name: '京东方A', market: 'ashare', addedAt: Date.now() },
      { code: 'SZ.300750', name: '宁德时代', market: 'ashare', addedAt: Date.now() + 1 },
    ],
    createdAt: Date.now(),
    updatedAt: Date.now(),
  },
  {
    id: 'pg_default_finance',
    name: '金融股组合',
    description: '金融板块核心标的',
    stocks: [
      { code: 'SH.600000', name: '浦发银行', market: 'ashare', addedAt: Date.now() },
      { code: 'SZ.000001', name: '平安银行', market: 'ashare', addedAt: Date.now() + 1 },
    ],
    createdAt: Date.now() + 1000,
    updatedAt: Date.now() + 1000,
  },
];

export const usePortfolioGroupStore = create<PortfolioGroupState>()(
  persist(
    (set, get) => ({
      groups: DEFAULT_GROUPS,
      activeGroupId: DEFAULT_GROUPS[0]?.id ?? null,

      createGroup: (name, description) => {
        const id = genId();
        const now = Date.now();
        const group: PortfolioGroup = {
          id,
          name: name.trim() || `组合 ${get().groups.length + 1}`,
          description,
          stocks: [],
          createdAt: now,
          updatedAt: now,
        };
        set((s) => ({ groups: [...s.groups, group] }));
        return id;
      },

      updateGroup: (id, patch) =>
        set((s) => ({
          groups: s.groups.map((g) =>
            g.id === id ? { ...g, ...patch, updatedAt: Date.now() } : g,
          ),
        })),

      deleteGroup: (id) =>
        set((s) => {
          const groups = s.groups.filter((g) => g.id !== id);
          const activeGroupId =
            s.activeGroupId === id ? (groups[0]?.id ?? null) : s.activeGroupId;
          return { groups, activeGroupId };
        }),

      setActiveGroup: (activeGroupId) => set({ activeGroupId }),

      addStock: (groupId, stock) =>
        set((s) => ({
          groups: s.groups.map((g) => {
            if (g.id !== groupId) return g;
            if (g.stocks.some((x) => x.code === stock.code)) return g;
            return {
              ...g,
              stocks: [...g.stocks, { ...stock, addedAt: Date.now() }],
              updatedAt: Date.now(),
            };
          }),
        })),

      removeStock: (groupId, code) =>
        set((s) => ({
          groups: s.groups.map((g) =>
            g.id === groupId
              ? {
                  ...g,
                  stocks: g.stocks.filter((x) => x.code !== code),
                  updatedAt: Date.now(),
                }
              : g,
          ),
        })),

      hasStock: (groupId, code) => {
        const g = get().groups.find((x) => x.id === groupId);
        return g ? g.stocks.some((x) => x.code === code) : false;
      },

      getActiveGroup: () => {
        const { groups, activeGroupId } = get();
        return groups.find((g) => g.id === activeGroupId) ?? null;
      },

      getActiveStocks: () => {
        const { groups, activeGroupId } = get();
        const g = groups.find((x) => x.id === activeGroupId);
        return g ? g.stocks : [];
      },
    }),
    {
      name: 'portfolio-groups.v1',
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({ groups: s.groups, activeGroupId: s.activeGroupId }),
    },
  ),
);
