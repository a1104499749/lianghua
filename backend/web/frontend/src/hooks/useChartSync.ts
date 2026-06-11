/**
 * useChartSync hook.
 * Synchronizes crosshair time, scroll position, and visible range
 * across multiple chart instances (K-line, volume, indicator sub-charts).
 * Enhanced with chart registry for direct crosshair broadcasting.
 */

import { useState, useCallback, useRef } from 'react';
import type { IChartApi } from 'lightweight-charts';

export interface ChartSyncState {
  /** Current crosshair time (ISO string or timestamp) */
  crosshairTime: string | number | null;
  /** Visible range start */
  visibleFrom: string | number | null;
  /** Visible range end */
  visibleTo: string | number | null;
  /** Whether charts are currently syncing (prevents feedback loops) */
  isSyncing: boolean;
}

/** Internal chart registration entry */
interface ChartEntry {
  chart: IChartApi;
  cleanup: () => void;
}

interface UseChartSyncReturn {
  syncState: ChartSyncState;
  setCrosshairTime: (time: string | number | null) => void;
  setVisibleRange: (
    from: string | number | null,
    to: string | number | null,
  ) => void;
  setIsSyncing: (syncing: boolean) => void;
  resetSync: () => void;
  registerChart: (id: string, chart: IChartApi) => void;
  unregisterChart: (id: string) => void;
  broadcastCrosshair: (time: string) => void;
}

const INITIAL_STATE: ChartSyncState = {
  crosshairTime: null,
  visibleFrom: null,
  visibleTo: null,
  isSyncing: false,
};

/**
 * Hook for chart crosshair and viewport synchronization.
 *
 * Maintains a registry of all chart instances and broadcasts crosshair
 * position changes to all registered charts.
 *
 * @example
 * ```tsx
 * const { syncState, registerChart, unregisterChart } = useChartSync();
 *
 * // In a chart component's useEffect:
 * registerChart('main-chart', chartInstance);
 * return () => unregisterChart('main-chart');
 * ```
 */
export function useChartSync(): UseChartSyncReturn {
  const [syncState, setSyncState] = useState<ChartSyncState>(INITIAL_STATE);
  const syncingRef = useRef(false);

  /** Chart registry: id → ChartEntry */
  const chartRegistryRef = useRef<Map<string, ChartEntry>>(new Map());

  /**
   * Register a chart instance for tracking.
   * NOTE: Crosshair synchronization is handled exclusively by CanvasSyncManager.
   * This registry only tracks chart instances for lifecycle management.
   */
  const registerChart = useCallback((id: string, chart: IChartApi): void => {
    // If already registered, clean up first
    const existing = chartRegistryRef.current.get(id);
    if (existing) {
      existing.cleanup();
    }

    // No crosshair subscription here — CanvasSyncManager handles all crosshair sync.
    // This prevents scrollToPosition from shifting the main chart on hover.
    const cleanup = (): void => {
      // Nothing to clean up since we don't subscribe to events
    };

    chartRegistryRef.current.set(id, { chart, cleanup });
  }, []);

  /**
   * Unregister a chart instance and clean up its crosshair subscription.
   */
  const unregisterChart = useCallback((id: string): void => {
    const entry = chartRegistryRef.current.get(id);
    if (entry) {
      entry.cleanup();
      chartRegistryRef.current.delete(id);
    }
  }, []);

  /**
   * Broadcast crosshair time (state only — no scrolling).
   * CanvasSyncManager handles actual cross-chart crosshair positioning.
   */
  const broadcastCrosshair = useCallback((time: string): void => {
    setSyncState((prev) => ({
      ...prev,
      crosshairTime: time,
    }));
  }, []);

  const setCrosshairTime = useCallback(
    (time: string | number | null) => {
      if (syncingRef.current) return;
      setSyncState((prev) => ({ ...prev, crosshairTime: time }));
    },
    [],
  );

  const setVisibleRange = useCallback(
    (from: string | number | null, to: string | number | null) => {
      if (syncingRef.current) return;
      setSyncState((prev) => ({
        ...prev,
        visibleFrom: from,
        visibleTo: to,
      }));
    },
    [],
  );

  const setIsSyncing = useCallback((syncing: boolean) => {
    syncingRef.current = syncing;
    setSyncState((prev) => ({ ...prev, isSyncing: syncing }));
  }, []);

  const resetSync = useCallback(() => {
    syncingRef.current = false;
    setSyncState(INITIAL_STATE);
  }, []);

  return {
    syncState,
    setCrosshairTime,
    setVisibleRange,
    setIsSyncing,
    resetSync,
    registerChart,
    unregisterChart,
    broadcastCrosshair,
  };
}
