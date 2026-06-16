/**
 * KLineChartContainer - Bridges V2 stores and queries to the pure KLineChartEngine.
 *
 * Responsibilities:
 *   1. Fetch K-line data via useKLineQuery (talks to backend market_data)
 *   2. Resolve market config by stock code prefix (MarketRegistry)
 *   3. Bridge store-derived data (trade markers, indicator overlays) into Engine props
 *   4. Map crosshair updates back to UI state if needed
 *
 * This is the ONLY component that knows about V2 stores. The Engine below
 * is pure rendering — no business coupling.
 */
import React, { useMemo } from 'react';
import Box from '@mui/material/Box';
import { KLineChartEngine } from '../engine/KLineChartEngine';
import { MarketRegistry } from '../markets/MarketRegistry';
import { useKLineQuery } from '../hooks/useKLineQuery';
import type { ChartTypeVariant, KLineDataPoint } from '../types';
import type { KLinePeriod } from '../types/KLinePeriod';
import type { TradeMarker, OverlayLine, CrosshairUpdate } from '../engine/types';

export interface KLineChartContainerProps {
  /** Stock code, e.g. "SH.600000" or "HK.00700" */
  code: string;
  period: KLinePeriod;
  chartType: ChartTypeVariant;
  /** Pre-fetched trade markers (from portfolio store). Optional. */
  tradeMarkers?: TradeMarker[];
  /** Pre-computed overlay lines (from factor store). Optional. */
  overlayLines?: OverlayLine[];
  /** Display height in px. */
  height?: number;
  /** Start date (YYYY-MM-DD). Optional. */
  start?: string;
  /** End date (YYYY-MM-DD). Optional. */
  end?: string;
  /** Adjust type. Default 'FORWARD'. */
  adjust?: 'NONE' | 'FORWARD' | 'BACKWARD';
  /** Crosshair update callback. */
  onCrosshairUpdate?: (u: CrosshairUpdate) => void;
  /** Loading placeholder. */
  LoadingComponent?: React.ComponentType;
  /** Error placeholder. */
  ErrorComponent?: React.ComponentType<{ error: Error }>;
}

export const KLineChartContainer: React.FC<KLineChartContainerProps> = ({
  code,
  period,
  chartType,
  tradeMarkers = [],
  overlayLines = [],
  height = 500,
  start,
  end,
  adjust = 'FORWARD',
  onCrosshairUpdate,
  LoadingComponent,
  ErrorComponent,
}) => {
  // Resolve market config from stock code prefix (e.g. "SH." → ashare)
  const marketId = useMemo(() => {
    const upper = code.toUpperCase();
    for (const m of MarketRegistry.getAll()) {
      if (m.prefixes.some((p) => upper.startsWith(p.toUpperCase()))) {
        return m.id as 'ashare' | 'hkstock' | 'usstock';
      }
    }
    return MarketRegistry.getDefault().id as 'ashare' | 'hkstock' | 'usstock';
  }, [code]);

  const query = useKLineQuery({ code, period, start, end, adjust });

  if (query.isLoading) {
    const Loading = LoadingComponent ?? (() => <Box sx={{ p: 2 }}>Loading K-line data...</Box>);
    return <Loading />;
  }
  if (query.isError) {
    const ErrorC = ErrorComponent ?? (({ error }: { error: Error }) => (
      <Box sx={{ p: 2, color: 'error.main' }}>K-line fetch error: {error.message}</Box>
    ));
    return <ErrorC error={query.error as Error} />;
  }

  const data: KLineDataPoint[] = query.data?.data ?? [];

  return (
    <KLineChartEngine
      data={data}
      chartType={chartType}
      marketId={marketId}
      height={height}
      markers={tradeMarkers}
      overlayLines={overlayLines}
      onCrosshairUpdate={onCrosshairUpdate}
    />
  );
};

export default KLineChartContainer;
