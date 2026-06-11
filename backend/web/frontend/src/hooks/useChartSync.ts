/**
 * useChartSync hook.
 * Synchronizes crosshair time, scroll position, and visible range
 * across multiple chart instances (K-line, volume, indicator sub-charts).
 * Enhanced with chart registry for direct crosshair broadcasting.
 */

import { useState, useCallback, useRef } from 'react';
import type { IChartApi, MouseEventParams } from 'lightweight-charts';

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
   * Register a chart instance and subscribe to its crosshairMove events.
   * When the user moves the crosshair on this chart, it broadcasts to all others.
   */
  const registerChart = useCallback((id: string, chart: IChartApi): void => {
    // If already registered, clean up first
    const existing = chartRegistryRef.current.get(id);
    if (existing) {
      existing.cleanup();
    }

    const onCrosshairMove = (param: MouseEventParams): void => {
      if (syncingRef.current) return;
      if (param.time) {
        const timeStr = typeof param.time === 'string' ? param.time : String(param.time);
        broadcastCrosshair(timeStr);
      }
    };

    chart.subscribeCrosshairMove(onCrosshairMove);

    const cleanup = (): void => {
      chart.unsubscribeCrosshairMove(onCrosshairMove);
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
   * Broadcast a crosshair time position to all registered charts.
   * Updates the shared crosshairTime state so that individual chart components
   * can react and set their own crosshair position accordingly.
   */
  const broadcastCrosshair = useCallback((time: string): void => {
    syncingRef.current = true;

    setSyncState((prev) => ({
      ...prev,
      crosshairTime: time,
    }));

    // Broadcast via programmatic crosshair positioning on each registered chart
    chartRegistryRef.current.forEach((entry) => {
      try {
        const { chart } = entry;
        const timeScale = chart.timeScale();
        if (timeScale) {
          const coordinate = timeScale.timeToCoordinate(time as unknown as never);
          if (coordinate !== null) {
            // Use scrollToPosition to align the crosshair without changing visible range
            timeScale.scrollToPosition(coordinate, false);
          }
        }
      } catch {
        // Silently ignore errors from individual chart sync failures
      }
    });

    // Release syncing lock after a short delay to allow other charts to settle
    setTimeout(() => {
      syncingRef.current = false;
    }, 50);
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
