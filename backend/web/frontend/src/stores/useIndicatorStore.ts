/**
 * Technical indicator selection & parameter store (Zustand + devtools).
 * Tracks which overlay/independent indicators are active and their params.
 */

import { create } from 'zustand';
import { devtools } from 'zustand/middleware';

/** Per-indicator parameters as key-value pairs: { MA: { period: 5 }, MACD: { fast: 12, slow: 26, signal: 9 } } */
export type IndicatorParams = Record<string, Record<string, number>>;

interface IndicatorState {
  /** Active overlay indicator IDs (e.g. ['MA', 'BOLL']) */
  activeOverlay: string[];
  /** Active independent indicator IDs (e.g. ['MACD', 'RSI']) */
  activeIndependent: string[];
  /** Per-indicator parameter overrides: { MA: { period: 5 }, MACD: { fast: 12, slow: 26, signal: 9 } } */
  params: IndicatorParams;
  /** Per-sub-panel height in pixels: { 'MACD': 120, 'RSI': 100 } */
  subPanelHeights: Record<string, number>;

  // Actions
  toggleIndicator: (id: string, type: 'overlay' | 'independent') => void;
  updateParams: (id: string, params: Record<string, number>) => void;
  updateParam: (indicatorId: string, paramName: string, value: number) => void;
  setSubPanelHeight: (id: string, height: number) => void;
  resetIndicators: () => void;
  /** T03: Apply a preset — batch update multiple indicator params */
  applyPreset: (indicators: Record<string, Record<string, number>>) => void;
}

export const useIndicatorStore = create<IndicatorState>()(
  devtools(
    (set) => ({
      activeOverlay: ['MA'],
      activeIndependent: ["MACD", "RSI"],
      params: {},
      subPanelHeights: {},

      toggleIndicator: (id, type) =>
        set(
          (state) => {
            const key =
              type === 'overlay' ? 'activeOverlay' : 'activeIndependent';
            const active = state[key];
            const newActive = active.includes(id)
              ? active.filter((i) => i !== id)
              : [...active, id];
            return { [key]: newActive };
          },
          false,
          'toggleIndicator',
        ),

      updateParams: (id, params) =>
        set(
          (state) => ({
            params: { ...state.params, [id]: params },
          }),
          false,
          'updateParams',
        ),

      updateParam: (indicatorId, paramName, value) =>
        set(
          (state) => {
            const currentParams = state.params[indicatorId] ?? {};
            return {
              params: {
                ...state.params,
                [indicatorId]: { ...currentParams, [paramName]: value },
              },
            };
          },
          false,
          'updateParam',
        ),

      setSubPanelHeight: (id, height) =>
        set(
          (state) => ({
            subPanelHeights: { ...state.subPanelHeights, [id]: height },
          }),
          false,
          'setSubPanelHeight',
        ),

      resetIndicators: () =>
        set(
          { activeOverlay: ['MA'], activeIndependent: ["MACD", "RSI"], params: {}, subPanelHeights: {} },
          false,
          'resetIndicators',
        ),

      // T03: Apply preset — batch update params for multiple indicators
      applyPreset: (indicators) =>
        set(
          (state) => {
            const merged = { ...state.params };
            for (const [id, params] of Object.entries(indicators)) {
              merged[id] = { ...merged[id], ...params };
            }
            return { params: merged };
          },
          false,
          'applyPreset',
        ),
    }),
    { name: 'IndicatorStore' },
  ),
);
