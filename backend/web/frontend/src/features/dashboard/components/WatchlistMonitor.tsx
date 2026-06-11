/**
 * WatchlistMonitor - Real-time watchlist monitoring.
 */

import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Chip from '@mui/material/Chip';
import { COLORS } from '@/config/constants';
import { useStockStore } from '@/stores/useStockStore';
import { useStockStore as useStockActions } from '@/stores/useStockStore';

export default function WatchlistMonitor() {
  const watchlist = useStockStore((s) => s.watchlist);
  const setCurrentStock = useStockActions((s) => s.setCurrentStock);

  if (watchlist.length === 0) {
    return (
      <Box sx={{ textAlign: 'center', py: 2 }}>
        <Typography variant="body2" sx={{ color: COLORS.textMuted, fontSize: 12 }}>
          暂无自选股
        </Typography>
        <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
          在左侧股票列表中添加
        </Typography>
      </Box>
    );
  }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
      {watchlist.map((stock) => (
        <Box
          key={stock.code}
          onClick={() => setCurrentStock(stock.code)}
          sx={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            py: 0.75,
            px: 1,
            borderRadius: 1,
            bgcolor: COLORS.bgCard,
            cursor: 'pointer',
            '&:hover': { bgcolor: `${COLORS.bgCard}cc` },
          }}
        >
          <Box>
            <Typography variant="body2" sx={{ fontSize: 12, fontWeight: 500 }}>
              {stock.code}
            </Typography>
            <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
              {stock.name}
            </Typography>
          </Box>
          <Box sx={{ textAlign: 'right' }}>
            {stock.price !== undefined ? (
              <>
                <Typography variant="body2" sx={{ fontSize: 12, fontWeight: 500 }}>
                  {stock.price.toFixed(2)}
                </Typography>
                {stock.changePercent !== undefined && (
                  <Chip
                    label={`${stock.changePercent >= 0 ? '+' : ''}${stock.changePercent.toFixed(2)}%`}
                    size="small"
                    sx={{
                      height: 18,
                      fontSize: 10,
                      bgcolor: stock.changePercent >= 0 ? `${COLORS.colorUp}22` : `${COLORS.colorDown}22`,
                      color: stock.changePercent >= 0 ? COLORS.colorUp : COLORS.colorDown,
                    }}
                  />
                )}
              </>
            ) : (
              <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
                --
              </Typography>
            )}
          </Box>
        </Box>
      ))}
    </Box>
  );
}
