/**
 * OHLCVBar - Displays current OHLCV snapshot bar showing
 * Open, High, Low, Close, Volume, and price change info.
 *
 * When snapshot is null, shows placeholder dashes.
 */

import React from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import { COLORS } from '@/config/constants';
import type { OHLCVSnapshot, CrosshairDataPoint } from '@/types/kline';

interface OHLCVBarProps {
  /** Current OHLCV snapshot data; null shows placeholder */
  snapshot: OHLCVSnapshot | null;
  /** Crosshair hover data — takes precedence over snapshot when present */
  crosshairData?: CrosshairDataPoint | null;
  className?: string;
}

/** Format a price value to 2 decimal places */
function formatPrice(value: number): string {
  return value.toFixed(2);
}

/** Format volume to "万手" (divide by 10000, 1 decimal place) */
function formatVolume(value: number): string {
  const wan = value / 10000;
  if (wan >= 10000) {
    return `${(wan / 10000).toFixed(2)}亿手`;
  }
  return `${wan.toFixed(1)}万手`;
}

/** Format change percent with sign */
function formatChangePercent(value: number): string {
  const sign = value >= 0 ? '+' : '';
  return `${sign}${value.toFixed(2)}%`;
}

/** Format change amount with sign */
function formatChange(value: number): string {
  const sign = value >= 0 ? '+' : '';
  return `${sign}${value.toFixed(2)}`;
}

/** Individual stat cell: label with value */
const StatCell: React.FC<{
  label: string;
  value: string;
  color?: string;
  mono?: boolean;
}> = ({ label, value, color, mono = true }) => (
  <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
    <Typography
      component="span"
      sx={{ fontSize: 11, color: COLORS.textMuted, fontWeight: 500 }}
    >
      {label}:
    </Typography>
    <Typography
      component="span"
      sx={{
        fontSize: 11,
        fontWeight: 600,
        fontFamily: mono ? "'JetBrains Mono', 'Fira Code', monospace" : undefined,
        color: color ?? COLORS.textPrimary,
      }}
    >
      {value}
    </Typography>
  </Box>
);

const OHLCVBar: React.FC<OHLCVBarProps> = ({ snapshot, crosshairData, className }) => {
  // When hovering sub-chart, crosshairData has NaN OHLCV — fall back to snapshot for prices
  const hasOHLCV = crosshairData && !isNaN(crosshairData.open) && !isNaN(crosshairData.close);
  // Use crosshair OHLCV when hovering main chart, otherwise fallback to snapshot
  const ohlcvSource = hasOHLCV ? crosshairData : (snapshot ?? null);

  // Determine color for close/change based on direction
  const isUp: boolean = ohlcvSource ? ohlcvSource.close >= ohlcvSource.open : false;
  const changeColor: string = ohlcvSource
    ? isUp
      ? COLORS.colorUp
      : COLORS.colorDown
    : COLORS.textMuted;

  const isHovering = crosshairData !== null && crosshairData !== undefined;

  return (
    <Box
      className={className}
      sx={{
        display: 'flex',
        flexDirection: 'column',
        bgcolor: COLORS.bgPrimary,
        border: `1px solid ${COLORS.borderColor}`,
        borderRadius: '6px',
        px: 1.5,
        py: 1,
        gap: 0.5,
      }}
    >
      {/* Row 1: O H L C V + Visible Range High/Low */}
      <Box
        sx={{
          display: 'flex',
          alignItems: 'center',
          gap: 2.5,
          flexWrap: 'wrap',
        }}
      >
        <StatCell
          label="开"
          value={ohlcvSource ? formatPrice(ohlcvSource.open) : '--'}
        />
        <StatCell
          label="高"
          value={ohlcvSource ? formatPrice(ohlcvSource.high) : '--'}
        />
        <StatCell
          label="低"
          value={ohlcvSource ? formatPrice(ohlcvSource.low) : '--'}
        />
        <StatCell
          label="收"
          value={ohlcvSource ? formatPrice(ohlcvSource.close) : '--'}
          color={changeColor}
        />
        <StatCell
          label="量"
          value={ohlcvSource ? formatVolume(ohlcvSource.volume) : '--'}
        />
        {/* Visible range high/low (only when hovering main chart with stats) */}
        {isHovering && hasOHLCV && crosshairData?.visibleRange && (
          <>
            <StatCell
              label="视高"
              value={formatPrice(crosshairData.visibleRange.high)}
              color={COLORS.colorUp}
            />
            <StatCell
              label="视低"
              value={formatPrice(crosshairData.visibleRange.low)}
              color={COLORS.colorDown}
            />
          </>
        )}
      </Box>

      {/* Row 2: Change amount / Change percent + Indicator values */}
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 2.5, flexWrap: 'wrap' }}>
        {/* Change stats (only when not hovering and prevClose available) */}
        {!isHovering && snapshot && snapshot.prevClose !== undefined && (
          <>
            <StatCell
              label="涨跌幅"
              value={formatChangePercent(snapshot.changePercent)}
              color={changeColor}
            />
            <StatCell
              label="涨跌额"
              value={formatChange(snapshot.change)}
              color={changeColor}
            />
          </>
        )}
        {/* Indicator values at crosshair position */}
        {isHovering && crosshairData?.indicators && crosshairData.indicators.length > 0 && (
          <>
            {crosshairData.indicators.map((ind, index) => (
              <StatCell
                key={`${ind.label}-${index}`}
                label={ind.label}
                value={ind.value.toFixed(2)}
                color={ind.color}
              />
            ))}
          </>
        )}
      </Box>
    </Box>
  );
};

export default OHLCVBar;
