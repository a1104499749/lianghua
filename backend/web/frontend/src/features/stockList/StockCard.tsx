/**
 * StockCard - Individual stock item in the stock list.
 * Shows stock code, name, market badge, price, change, and delete action.
 * P1-6: Added mock real-time price and change percentage display.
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
}

/**
 * Generate a deterministic mock price from a stock code.
 * TODO: 替换为真实 WebSocket/API 推送的实时价格
 */
function getMockPrice(code: string): { price: number; changePercent: number } {
  let hash = 0;
  for (let i = 0; i < code.length; i++) {
    hash = ((hash << 5) - hash) + code.charCodeAt(i);
    hash |= 0;
  }
  const base = Math.abs(hash) % 300;
  const price = base + 10 + Math.sin(Date.now() / 60000 + hash) * 5;
  const changePercent = ((Math.sin(Date.now() / 120000 + hash * 1.3) * 3) + 0.2);
  return {
    price: Math.round(price * 100) / 100,
    changePercent: Math.round(changePercent * 100) / 100,
  };
}

const StockCard: React.FC<StockCardProps> = ({ stock, isActive, onClick, onDelete }) => {
  const { price, changePercent } = getMockPrice(stock.code);
  const isPositive = changePercent >= 0;
  const changeColor = isPositive ? COLORS.colorDown : COLORS.colorUp;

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

      {/* P1-6: Price display */}
      <Box sx={{ textAlign: 'right', mr: 0.5 }}>
        <Typography
          sx={{
            fontSize: 12,
            fontWeight: 600,
            color: COLORS.textPrimary,
            fontFamily: 'monospace',
            lineHeight: 1.2,
          }}
        >
          {price.toFixed(2)}
        </Typography>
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
