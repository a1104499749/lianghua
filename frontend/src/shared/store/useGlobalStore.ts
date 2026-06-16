/**
 * useGlobalStore — V3 全局状态（导航 + 布局）
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §5.2
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §2
 *
 * V3 状态拆分（单一职责）：
 *   - useGlobalStore（本 store）：导航 + 布局状态
 *   - useKLineLayoutStore：K 线 UI 状态（折叠/高度/markerFilters），8 领域共享
 *   - useKLineDataStore：K 线业务状态（symbol/period/adjustment/indicators）
 *   - useAppStore：WS 状态/进度/通知等运行时状态
 *
 * 持久化：localStorage（partialize 仅持久化用户偏好）
 */

import type { DomainType } from '@shared/types/common';
import { create } from 'zustand';
import { devtools, persist } from 'zustand/middleware';

/**
 * 自选股筛选 Tab
 */
export type WatchlistTab = 'watchlist' | 'holdings' | 'attention';

/**
 * 自选股排序字段
 */
export type WatchlistSortBy = 'change' | 'price' | 'name' | 'volume';

interface GlobalState {
  // === Core Navigation ===
  /** 当前领域 */
  currentDomain: DomainType;
  setCurrentDomain: (domain: DomainType) => void;

  /** 当前股票代码（如 "SZ.002594"） */
  currentSymbol: string;
  setCurrentSymbol: (symbol: string) => void;

  // === Panel Visibility ===
  /** 左侧栏是否折叠 */
  leftSidebarCollapsed: boolean;
  toggleLeftSidebar: () => void;
  setLeftSidebarCollapsed: (collapsed: boolean) => void;

  /** 右侧栏是否可见 */
  rightPanelVisible: boolean;
  toggleRightPanel: () => void;
  setRightPanelVisible: (visible: boolean) => void;

  // === Center Panel Sections ===
  /** MarketInsight 是否展开 */
  marketInsightExpanded: boolean;
  setMarketInsightExpanded: (expanded: boolean) => void;
  toggleMarketInsight: () => void;

  /** K 线左右分栏比例（LEFT 占比，0.25 ~ 0.6） */
  klineLeftRightRatio: number;
  setKlineLeftRightRatio: (ratio: number) => void;

  // === Watchlist UI ===
  /** 自选股当前 Tab */
  watchlistActiveTab: WatchlistTab;
  setWatchlistActiveTab: (tab: WatchlistTab) => void;

  /** 自选股排序字段 */
  watchlistSortBy: WatchlistSortBy;
  setWatchlistSortBy: (by: WatchlistSortBy) => void;
}

export const useGlobalStore = create<GlobalState>()(
  devtools(
    persist(
      (set) => ({
        // === Core Navigation ===
        currentDomain: 'market-data',
        setCurrentDomain: (currentDomain) => set({ currentDomain }),

        currentSymbol: 'SZ.000725',
        setCurrentSymbol: (currentSymbol) => set({ currentSymbol }),

        // === Panel Visibility ===
        leftSidebarCollapsed: false,
        toggleLeftSidebar: () => set((s) => ({ leftSidebarCollapsed: !s.leftSidebarCollapsed })),
        setLeftSidebarCollapsed: (leftSidebarCollapsed) => set({ leftSidebarCollapsed }),

        rightPanelVisible: true,
        toggleRightPanel: () => set((s) => ({ rightPanelVisible: !s.rightPanelVisible })),
        setRightPanelVisible: (rightPanelVisible) => set({ rightPanelVisible }),

        // === Center Panel Sections ===
        marketInsightExpanded: true,
        setMarketInsightExpanded: (marketInsightExpanded) => set({ marketInsightExpanded }),
        toggleMarketInsight: () => set((s) => ({ marketInsightExpanded: !s.marketInsightExpanded })),

        klineLeftRightRatio: 0.42,
        setKlineLeftRightRatio: (ratio) => set({ klineLeftRightRatio: Math.max(0.25, Math.min(0.6, ratio)) }),

        // === Watchlist UI ===
        watchlistActiveTab: 'watchlist',
        setWatchlistActiveTab: (watchlistActiveTab) => set({ watchlistActiveTab }),

        watchlistSortBy: 'change',
        setWatchlistSortBy: (watchlistSortBy) => set({ watchlistSortBy }),
      }),
      {
        name: 'global-store-v3',
        partialize: (state) => ({
          currentDomain: state.currentDomain,
          currentSymbol: state.currentSymbol,
          leftSidebarCollapsed: state.leftSidebarCollapsed,
          rightPanelVisible: state.rightPanelVisible,
          marketInsightExpanded: state.marketInsightExpanded,
          klineLeftRightRatio: state.klineLeftRightRatio,
          watchlistActiveTab: state.watchlistActiveTab,
          watchlistSortBy: state.watchlistSortBy,
        }),
      },
    ),
    { name: 'GlobalStore-v3' },
  ),
);
