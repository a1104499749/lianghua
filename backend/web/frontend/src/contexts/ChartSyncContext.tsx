/**
 * ChartSyncContext.
 * Provides chart synchronization state to all chart components via React Context.
 * Use with useChartSync hook to share crosshair/viewport across multiple chart panels.
 * Enhanced with chart registry for direct crosshair broadcasting.
 */

import React, {
  createContext,
  useContext,
  useRef,
  useEffect,
  type ReactNode,
} from 'react';
import type { IChartApi, ISeriesApi, SeriesType, Time } from 'lightweight-charts';
import { useChartSync, type ChartSyncState } from '@/hooks/useChartSync';
import { CanvasSyncManager } from '@/features/kline/core/CanvasSyncManager';

interface ChartSyncContextValue {
  syncState: ChartSyncState;
  setCrosshairTime: (time: string | number | null) => void;
  setVisibleRange: (
    from: string | number | null,
    to: string | number | null,
  ) => void;
  setIsSyncing: (syncing: boolean) => void;
  resetSync: () => void;
  registerChart: (id: string, chart: IChartApi, mainSeries?: ISeriesApi<SeriesType>, getPriceAtTime?: (time: Time) => number | null) => void;
  unregisterChart: (id: string) => void;
  setMainSeries: (id: string, series: ISeriesApi<SeriesType>) => void;
  setPriceResolver: (id: string, resolver: (time: Time) => number | null) => void;
  /** T02: CanvasSyncManager instance for advanced sync */
  canvasSyncManager: CanvasSyncManager | null;
}

const ChartSyncContext = createContext<ChartSyncContextValue | null>(null);

interface ChartSyncProviderProps {
  children: ReactNode;
}

/**
 * Provider component — wrap chart containers with this to enable sync.
 *
 * @example
 * ```tsx
 * <ChartSyncProvider>
 *   <KLineChart />
 *   <VolumeChart />
 *   <IndicatorChart />
 * </ChartSyncProvider>
 * ```
 */
export const ChartSyncProvider: React.FC<ChartSyncProviderProps> = ({
  children,
}) => {
  const chartSync = useChartSync();

  // T02: Create CanvasSyncManager instance for the provider lifetime
  const canvasSyncRef = useRef<CanvasSyncManager | null>(null);
  if (!canvasSyncRef.current) {
    canvasSyncRef.current = new CanvasSyncManager();
  }

  // Cleanup on unmount
  useEffect(() => {
    const mgr = canvasSyncRef.current;
    return () => {
      mgr?.destroy();
      canvasSyncRef.current = null;
    };
  }, []);

  return (
    <ChartSyncContext.Provider
      value={{
        ...chartSync,
        registerChart: (id: string, chart: IChartApi, mainSeries?: ISeriesApi<SeriesType>, getPriceAtTime?: (time: Time) => number | null) => {
          // Only CanvasSyncManager handles crosshair & time-scale sync.
          // useChartSync.registerChart only tracks instances (no crosshair subscription).
          chartSync.registerChart(id, chart);
          canvasSyncRef.current?.registerChart(id, chart, mainSeries, getPriceAtTime);
        },
        unregisterChart: (id: string) => {
          chartSync.unregisterChart(id);
          canvasSyncRef.current?.unregisterChart(id);
        },
        setMainSeries: (id: string, series: ISeriesApi<SeriesType>) => {
          canvasSyncRef.current?.setMainSeries(id, series);
        },
        setPriceResolver: (id: string, resolver: (time: Time) => number | null) => {
          canvasSyncRef.current?.setPriceResolver(id, resolver);
        },
        canvasSyncManager: canvasSyncRef.current,
      }}
    >
      {children}
    </ChartSyncContext.Provider>
  );
};

/**
 * Hook to access chart sync context.
 * Must be used within a <ChartSyncProvider>.
 *
 * @throws Error if used outside a ChartSyncProvider
 */
export function useChartSyncContext(): ChartSyncContextValue {
  const context = useContext(ChartSyncContext);
  if (!context) {
    throw new Error(
      'useChartSyncContext must be used within a <ChartSyncProvider>',
    );
  }
  return context;
}

/**
 * Optional variant: returns null when no ChartSyncProvider is mounted.
 * Use this in components that may or may not be inside a sync provider.
 */
export function useOptionalChartSyncContext(): ChartSyncContextValue | null {
  return useContext(ChartSyncContext);
}

export default ChartSyncContext;
