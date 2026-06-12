/**
 * StockCard - Individual stock item in the stock list.
 * Shows stock code, name, market badge, real-time price, change, and delete action.
 * P1-6: Price display (now uses real-time snapshot data when available).
 */

import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import IconButton from '@mui/material/IconButton';
import CloseIcon from '@mui/icons-material/Close';
import { COLORS } from '@/config/constants';
import { getMarketColor, getMarketBgColor } from '@/theme/palette';
import type { StockInfo } from '@/types/stock';

interface StockCardProps {
  stock: StockInfo;
  isActive: boolean;
  onClick: () => void;
  onDelete: () => void;
  /** Real-time price from market snapshot (optional) */
  realPrice?: number;
  /** Real-time change percent from market snapshot (optional) */
  realChangePercent?: number;
}

const StockCard: React.FC<StockCardProps> = ({ stock, isActive, onClick, onDelete, realPrice, realChangePercent }) => {
  // Use real snapshot price if available; otherwise show "--"
  const hasRealPrice = realPrice !== undefined && realPrice > 0;
  const price = hasRealPrice ? realPrice : null;
  const changePercent = hasRealPrice ? (realChangePercent ?? 0) : null;
  const isPositive = (changePercent ?? 0) >= 0;
  const changeColor = isPositive ? COLORS.colorUp : COLORS.colorDown;

  return (
    <Box
      onClick={onClick}
      sx={{
        display: 'flex',
        alignItems: 'center',
        px: 2,
        py: 1.25,
        cursor: 'pointer',
        transition: 'all 0.15s ease',
        borderLeft: `3px solid ${isActive ? COLORS.accentPrimary : 'transparent'}`,
        bgcolor: isActive ? 'rgba(59, 130, 246, 0.1)' : 'transparent',
        '&:hover': {
          bgcolor: isActive ? 'rgba(59, 130, 246, 0.15)' : '#292e36',
        },
      }}
    >
      <Box sx={{ flex: 1, minWidth: 0 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          <Typography
            sx={{
              fontSize: 13,
              fontWeight: 500,
              color: isActive ? COLORS.accentPrimary : COLORS.textPrimary,
              overflow: 'hidden',
              textOverflow: 'ellipsis',
              whiteSpace: 'nowrap',
            }}
          >
            {stock.name}
          </Typography>
          <Box
            sx={{
              px: 0.5,
              py: 0.15,
              borderRadius: 0.5,
              fontSize: 10,
              fontWeight: 500,
              color: getMarketColor(stock.market),
              bgcolor: getMarketBgColor(stock.market),
              flexShrink: 0,
            }}
          >
            {stock.market}
          </Box>
        </Box>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          <Typography
            sx={{
              fontSize: 11,
              color: COLORS.textMuted,
              fontFamily: 'monospace',
            }}
          >
            {stock.code}
          </Typography>
        </Box>
      </Box>

      {/* Price display — real snapshot or placeholder */}
      <Box sx={{ textAlign: 'right', mr: 0.5 }}>
        <Typography
          sx={{
            fontSize: 12,
            fontWeight: 600,
            color: hasRealPrice ? COLORS.textPrimary : COLORS.textMuted,
            fontFamily: 'monospace',
            lineHeight: 1.2,
          }}
        >
          {price !== null ? price.toFixed(2) : '--'}
        </Typography>
        {changePercent !== null && hasRealPrice && (
          <Typography
            sx={{
              fontSize: 10,
              fontWeight: 500,
              color: changeColor,
              fontFamily: 'monospace',
              lineHeight: 1.2,
            }}
          >
            {isPositive ? '+' : ''}{changePercent.toFixed(2)}%
          </Typography>
        )}
      </Box>

      <IconButton
        size="small"
        onClick={(e) => {
          e.stopPropagation();
          onDelete();
        }}
        sx={{
          opacity: 0.5,
          '&:hover': { opacity: 1, color: COLORS.colorUp },
        }}
      >
        <CloseIcon sx={{ fontSize: 14 }} />
      </IconButton>
    </Box>
  );
};

export default StockCard;
