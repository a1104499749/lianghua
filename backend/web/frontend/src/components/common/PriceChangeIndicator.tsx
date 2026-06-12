/**
 * PriceChangeIndicator - Displays price with change percentage.
 *
 * Shows price and change% in a chip-like component.
 * Color: red for gain, green for loss (China market convention).
 */

import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import { getChangeColor } from '@/utils/formatters';

interface PriceChangeIndicatorProps {
  /** Current price */
  price: number;
  /** Change percentage */
  changePct: number;
  /** Change amount (optional) */
  changeAmount?: number;
  /** Size variant */
  size?: 'small' | 'medium';
}

/**
 * Component to display price with change percentage.
 *
 * @param props - Component props
 * @returns React component
 */
export function PriceChangeIndicator({
  price,
  changePct,
  changeAmount,
  size = 'medium',
}: PriceChangeIndicatorProps) {
  const color = getChangeColor(changePct);
  const isPositive = changePct > 0;
  const isZero = changePct === 0;

  const fontSize = size === 'small' ? 11 : 13;
  const pctFontSize = size === 'small' ? 10 : 12;

  return (
    <Box sx={{ textAlign: 'right' }}>
      <Typography
        sx={{
          fontSize,
          fontWeight: 600,
          color: isZero ? '#9e9e9e' : '#fff',
          fontFamily: 'monospace',
          lineHeight: 1.2,
        }}
      >
        {price > 0 ? price.toFixed(2) : '--'}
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
        {isPositive && '+'}
        {changePct.toFixed(2)}%
        {changeAmount !== undefined && (
          <span style={{ fontSize: pctFontSize - 1, marginLeft: 2 }}>
            ({isPositive ? '+' : ''}{changeAmount.toFixed(2)})
          </span>
        )}
      </Typography>
    </Box>
  );
}

export default PriceChangeIndicator;
