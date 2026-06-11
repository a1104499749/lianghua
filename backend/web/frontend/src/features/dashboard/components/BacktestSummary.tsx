/**
 * BacktestSummary - Recent backtest results summary.
 */

import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Chip from '@mui/material/Chip';
import { COLORS } from '@/config/constants';
import { useDashboardBacktests } from '../hooks/useDashboard';

export default function BacktestSummary() {
  const { data: backtests, isLoading } = useDashboardBacktests();

  if (isLoading) {
    return (
      <Typography variant="body2" sx={{ color: COLORS.textMuted, textAlign: 'center', py: 2, fontSize: 12 }}>
        加载中...
      </Typography>
    );
  }

  if (!backtests || backtests.length === 0) {
    return (
      <Box sx={{ textAlign: 'center', py: 2 }}>
        <Typography variant="body2" sx={{ color: COLORS.textMuted, fontSize: 12 }}>
          暂无回测记录
        </Typography>
      </Box>
    );
  }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
      {backtests.slice(0, 5).map((bt, i) => (
        <Box
          key={i}
          sx={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            py: 0.75,
            px: 1,
            borderRadius: 1,
            bgcolor: COLORS.bgCard,
          }}
        >
          <Box>
            <Typography variant="body2" sx={{ fontSize: 12, fontWeight: 500 }}>
              {bt.code}
            </Typography>
            <Box sx={{ display: 'flex', gap: 0.5, mt: 0.25 }}>
              <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
                {bt.strategy}
              </Typography>
              <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
                {bt.run_date}
              </Typography>
            </Box>
          </Box>
          <Box sx={{ display: 'flex', gap: 1, alignItems: 'center' }}>
            <Chip
              label={`${(bt.total_return * 100).toFixed(1)}%`}
              size="small"
              sx={{
                height: 18,
                fontSize: 10,
                bgcolor: bt.total_return >= 0 ? `${COLORS.colorUp}22` : `${COLORS.colorDown}22`,
                color: bt.total_return >= 0 ? COLORS.colorUp : COLORS.colorDown,
              }}
            />
            <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
              夏普 {bt.sharpe_ratio.toFixed(2)}
            </Typography>
          </Box>
        </Box>
      ))}
    </Box>
  );
}
