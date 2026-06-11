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
import type { OHLCVSnapshot } from '@/types/kline';

interface OHLCVBarProps {
  /** Current OHLCV snapshot data; null shows placeholder */
  snapshot: OHLCVSnapshot | null;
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

const OHLCVBar: React.FC<OHLCVBarProps> = ({ snapshot, className }) => {
  // Determine color for close/change based on direction
  const isUp: boolean = snapshot ? snapshot.close >= snapshot.open : false;
  const changeColor: string = snapshot
    ? isUp
      ? COLORS.colorUp
      : COLORS.colorDown
    : COLORS.textMuted;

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
      {/* Row 1: O H L C V */}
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
          value={snapshot ? formatPrice(snapshot.open) : '--'}
        />
        <StatCell
          label="高"
          value={snapshot ? formatPrice(snapshot.high) : '--'}
        />
        <StatCell
          label="低"
          value={snapshot ? formatPrice(snapshot.low) : '--'}
        />
        <StatCell
          label="收"
          value={snapshot ? formatPrice(snapshot.close) : '--'}
          color={changeColor}
        />
        <StatCell
          label="量"
          value={snapshot ? formatVolume(snapshot.volume) : '--'}
        />
      </Box>

      {/* Row 2: Change amount / Change percent (only when prevClose available) */}
      {snapshot && snapshot.prevClose !== undefined && (
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 2.5 }}>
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
        </Box>
      )}
    </Box>
  );
};

export default OHLCVBar;
