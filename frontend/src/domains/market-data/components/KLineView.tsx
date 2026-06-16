/**
 * KLineView - Top-level K-line page component.
 *
 * Composes:
 *   - KLineChartContainer (data fetching + engine wiring)
 *   - PeriodSelector + ChartTypeSelector (UI controls)
 *
 * Manages local UI state (current period, current chart type) only.
 * Does NOT access any global store directly — all data is passed in
 * via props from the parent route.
 */
import React, { useState } from 'react';
import Box from '@mui/material/Box';
import Stack from '@mui/material/Stack';
import { KLineChartContainer } from './KLineChartContainer';
import { PeriodSelector } from './PeriodSelector';
import { ChartTypeSelector } from './ChartTypeSelector';
import type { ChartTypeVariant } from '../types';
import type { KLinePeriod } from '../types/KLinePeriod';
import type { TradeMarker, OverlayLine, CrosshairUpdate } from '../engine/types';

export interface KLineViewProps {
  code: string;
  defaultPeriod?: KLinePeriod;
  defaultChartType?: ChartTypeVariant;
  tradeMarkers?: TradeMarker[];
  overlayLines?: OverlayLine[];
  height?: number;
  onCrosshairUpdate?: (u: CrosshairUpdate) => void;
}

export const KLineView: React.FC<KLineViewProps> = ({
  code,
  defaultPeriod = 'K_DAY',
  defaultChartType = 'candlestick',
  tradeMarkers,
  overlayLines,
  height = 500,
  onCrosshairUpdate,
}) => {
  const [period, setPeriod] = useState<KLinePeriod>(defaultPeriod);
  const [chartType, setChartType] = useState<ChartTypeVariant>(defaultChartType);

  return (
    <Box>
      <Stack direction="row" spacing={1} sx={{ p: 1, alignItems: 'center' }}>
        <PeriodSelector value={period} onChange={setPeriod} />
        <ChartTypeSelector
          value={chartType}
          marketId="ashare"  // overridden by container based on code prefix
          onChange={setChartType}
        />
        <Box sx={{ flex: 1 }} />
      </Stack>
      <KLineChartContainer
        code={code}
        period={period}
        chartType={chartType}
        tradeMarkers={tradeMarkers}
        overlayLines={overlayLines}
        height={height}
        onCrosshairUpdate={onCrosshairUpdate}
      />
    </Box>
  );
};

export default KLineView;
