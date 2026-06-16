/**
 * useKLineLayoutStore — K 线布局 UI 状态（8 领域共享）
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §5.3
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.3
 *
 * 与 useKLineDataStore 的区别：
 *   - 本 store（shared/）：UI 状态（折叠/高度/markerFilters），8 领域共享
 *   - useKLineDataStore（domains/market-data/）：业务状态（symbol/period/adjustment）
 *
 * 持久化：localStorage（用户偏好）
 */

import type { DomainType } from '@shared/types/common';
import type { MarkerSource } from '@shared/types/kline';
import { create } from 'zustand';
import { devtools, persist } from 'zustand/middleware';

interface KLineLayoutState {
  // === 按领域独立折叠（report 默认折叠） ===
  collapsedByDomain: Record<DomainType, boolean>;
  setCollapsed: (domain: DomainType, collapsed: boolean) => void;
  toggleCollapsed: (domain: DomainType) => void;

  // === 按领域独立高度（px，0 表示自适应） ===
  heightByDomain: Record<DomainType, number>;
  setHeight: (domain: DomainType, height: number) => void;

  // === markers 来源筛选 ===
  markerFilters: Record<MarkerSource, boolean>;
  toggleMarkerFilter: (source: MarkerSource) => void;
  setMarkerFilter: (source: MarkerSource, enabled: boolean) => void;
  setAllMarkerFilters: (enabled: boolean) => void;
}

/**
 * 默认折叠状态（report 默认折叠，K 线可选型）
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.5
 */
const DEFAULT_COLLAPSED: Record<DomainType, boolean> = {
  'market-data': false,
  factor: false,
  strategy: false,
  backtest: false,
  portfolio: false,
  monitor: false,
  report: true, // K 线可选型，默认折叠
  risk: false,
};

/**
 * 默认高度（0 表示自适应，由内容决定）
 */
const DEFAULT_HEIGHT: Record<DomainType, number> = {
  'market-data': 0,
  factor: 0,
  strategy: 0,
  backtest: 0,
  portfolio: 0,
  monitor: 0,
  report: 0,
  risk: 0,
};

/**
 * 默认 marker 筛选（全部启用）
 */
const DEFAULT_MARKER_FILTERS: Record<MarkerSource, boolean> = {
  factor: true,
  strategy: true,
  portfolio: true,
  risk: true,
  backtest: true,
  monitor: true,
};

export const useKLineLayoutStore = create<KLineLayoutState>()(
  devtools(
    persist(
      (set) => ({
        collapsedByDomain: DEFAULT_COLLAPSED,
        setCollapsed: (domain, collapsed) =>
          set((s) => ({
            collapsedByDomain: { ...s.collapsedByDomain, [domain]: collapsed },
          })),
        toggleCollapsed: (domain) =>
          set((s) => ({
            collapsedByDomain: { ...s.collapsedByDomain, [domain]: !s.collapsedByDomain[domain] },
          })),

        heightByDomain: DEFAULT_HEIGHT,
        setHeight: (domain, height) =>
          set((s) => ({
            heightByDomain: { ...s.heightByDomain, [domain]: Math.max(0, height) },
          })),

        markerFilters: DEFAULT_MARKER_FILTERS,
        toggleMarkerFilter: (source) =>
          set((s) => ({
            markerFilters: { ...s.markerFilters, [source]: !s.markerFilters[source] },
          })),
        setMarkerFilter: (source, enabled) =>
          set((s) => ({
            markerFilters: { ...s.markerFilters, [source]: enabled },
          })),
        setAllMarkerFilters: (enabled) =>
          set(() => ({
            markerFilters: {
              factor: enabled,
              strategy: enabled,
              portfolio: enabled,
              risk: enabled,
              backtest: enabled,
              monitor: enabled,
            },
          })),
      }),
      {
        name: 'kline-layout-store-v3',
        partialize: (state) => ({
          collapsedByDomain: state.collapsedByDomain,
          heightByDomain: state.heightByDomain,
          markerFilters: state.markerFilters,
        }),
      },
    ),
    { name: 'KLineLayoutStore-v3' },
  ),
);
