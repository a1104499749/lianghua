/**
 * HoldingPnlIndicator - Displays holding PnL (profit/loss) amount and percentage.
 *
 * Shows unrealized PnL with color coding.
 * Color: red for profit, green for loss (China market convention).
 */

import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import { getChangeColor, formatMoney } from '@/utils/formatters';

interface HoldingPnlIndicatorProps {
  /** Unrealized PnL amount */
  unrealizedPnl: number;
  /** Unrealized PnL percentage */
  unrealizedPnlPct: number;
  /** Size variant */
  size?: 'small' | 'medium';
  /** Layout direction */
  direction?: 'column' | 'row';
}

/**
 * Component to display holding PnL (profit/loss).
 *
 * @param props - Component props
 * @returns React component
 */
export function HoldingPnlIndicator({
  unrealizedPnl,
  unrealizedPnlPct,
  size = 'medium',
  direction = 'column',
}: HoldingPnlIndicatorProps) {
  const color = getChangeColor(unrealizedPnl);
  const isPositive = unrealizedPnl > 0;
  const isZero = unrealizedPnl === 0;

  const fontSize = size === 'small' ? 11 : 13;
  const pctFontSize = size === 'small' ? 10 : 12;

  return (
    <Box
      sx={{
        display: 'flex',
        flexDirection: direction === 'column' ? 'column' : 'row',
        alignItems: direction === 'row' ? 'center' : 'flex-start',
        gap: direction === 'row' ? 0.5 : 0,
      }}
    >
      <Typography
        sx={{
          fontSize,
          fontWeight: 600,
          color,
          fontFamily: 'monospace',
          lineHeight: 1.2,
        }}
      >
        {isPositive && '+'}
        {formatMoney(unrealizedPnl)}
      </Typography>
      <Typography
        sx={{
          fontSize: pctFontSize,
          fontWeight: 500,
          color,
          fontFamily: 'monospace',
          lineHeight: 1.2,
        }}
      >
        ({isPositive && '+'}
        {unrealizedPnlPct.toFixed(2)}%)
      </Typography>
    </Box>
  );
}

export default HoldingPnlIndicator;
