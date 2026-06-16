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

import Box from '@mui/material/Box';
import Stack from '@mui/material/Stack';
import type React from 'react';
import { useState } from 'react';
import type { CrosshairUpdate, OverlayLine, TradeMarker } from '../engine/types';
import type { ChartTypeVariant } from '../types';
import type { KLinePeriod } from '../types/KLinePeriod';
import { ChartTypeSelector } from './ChartTypeSelector';
import { KLineChartContainer } from './KLineChartContainer';
import { PeriodSelector } from './PeriodSelector';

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
          marketId="ashare" // overridden by container based on code prefix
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
