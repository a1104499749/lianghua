/**
 * useRiskStore - 风险事件 store.
 *
 * Centralizes risk-related markers so the K-line chart, dashboard, and
 * right-panel risk alerts all observe a single source of truth.
 *
 * Source: 风险仪表盘 / 风控规则触发 / 持仓风险检查.
 * Sink: KLineChart.riskMarkers prop, RightPanel 风险预警 tab.
 */

import { create } from 'zustand';
import { devtools } from 'zustand/middleware';
import type { RiskMarker } from '@/types/kline';

interface RiskState {
  /** Risk event markers to be rendered on the K-line chart. */
  riskMarkers: RiskMarker[];
  /** Last full-replace timestamp; used for change detection. */
  lastUpdated: number;

  /** Replace all risk markers (used when switching stocks). */
  setRiskMarkers: (markers: RiskMarker[]) => void;
  /** Append a single risk marker. */
  addRiskMarker: (marker: RiskMarker) => void;
  /** Remove a single risk marker by id. */
  removeRiskMarker: (id: string) => void;
  /** Clear all markers. */
  clearRiskMarkers: () => void;
}

export const useRiskStore = create<RiskState>()(
  devtools(
    (set) => ({
      riskMarkers: [],
      lastUpdated: 0,

      setRiskMarkers: (markers) =>
        set(
          { riskMarkers: [...markers], lastUpdated: Date.now() },
          false,
          'setRiskMarkers',
        ),

      addRiskMarker: (marker) =>
        set(
          (s) => {
            if (s.riskMarkers.some((m) => m.id === marker.id)) return s;
            return {
              riskMarkers: [...s.riskMarkers, marker],
              lastUpdated: Date.now(),
            };
          },
          false,
          'addRiskMarker',
        ),

      removeRiskMarker: (id) =>
        set(
          (s) => ({
            riskMarkers: s.riskMarkers.filter((m) => m.id !== id),
            lastUpdated: Date.now(),
          }),
          false,
          'removeRiskMarker',
        ),

      clearRiskMarkers: () =>
        set({ riskMarkers: [], lastUpdated: Date.now() }, false, 'clearRiskMarkers'),
    }),
    { name: 'RiskStore' },
  ),
);
