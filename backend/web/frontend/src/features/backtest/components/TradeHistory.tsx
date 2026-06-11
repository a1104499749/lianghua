/**
 * TradeHistory - Table displaying backtest trade records.
 */

import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Table from '@mui/material/Table';
import TableBody from '@mui/material/TableBody';
import TableCell from '@mui/material/TableCell';
import TableContainer from '@mui/material/TableContainer';
import TableHead from '@mui/material/TableHead';
import TableRow from '@mui/material/TableRow';
import Chip from '@mui/material/Chip';
import { COLORS } from '@/config/constants';
import type { BacktestTrade } from '@/types/backtest';

interface TradeHistoryProps {
  trades: BacktestTrade[];
}

export default function TradeHistory({ trades }: TradeHistoryProps) {
  if (trades.length === 0) {
    return (
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'center', py: 3 }}>
        <Typography variant="body2" sx={{ color: COLORS.textMuted }}>
          暂无交易记录
        </Typography>
      </Box>
    );
  }

  return (
    <TableContainer sx={{ maxHeight: 300 }}>
      <Table size="small" stickyHeader>
        <TableHead>
          <TableRow>
            <TableCell sx={{ py: 0.5, fontSize: 11 }}>时间</TableCell>
            <TableCell sx={{ py: 0.5, fontSize: 11 }}>类型</TableCell>
            <TableCell sx={{ py: 0.5, fontSize: 11 }} align="right">价格</TableCell>
            <TableCell sx={{ py: 0.5, fontSize: 11 }} align="right">数量</TableCell>
            <TableCell sx={{ py: 0.5, fontSize: 11 }} align="right">盈亏</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {trades.slice(0, 50).map((trade, i) => (
            <TableRow key={i} hover>
              <TableCell sx={{ py: 0.5, fontSize: 11 }}>
                {trade.time}
              </TableCell>
              <TableCell sx={{ py: 0.5 }}>
                <Chip
                  label={trade.type === 'buy' ? '买入' : '卖出'}
                  size="small"
                  sx={{
                    height: 20,
                    fontSize: 10,
                    bgcolor: trade.type === 'buy' ? `${COLORS.colorUp}22` : `${COLORS.colorDown}22`,
                    color: trade.type === 'buy' ? COLORS.colorUp : COLORS.colorDown,
                  }}
                />
              </TableCell>
              <TableCell sx={{ py: 0.5, fontSize: 11 }} align="right">
                {trade.price.toFixed(2)}
              </TableCell>
              <TableCell sx={{ py: 0.5, fontSize: 11 }} align="right">
                {trade.quantity}
              </TableCell>
              <TableCell
                sx={{
                  py: 0.5,
                  fontSize: 11,
                  color: (trade.pnl ?? 0) >= 0 ? COLORS.colorUp : COLORS.colorDown,
                }}
                align="right"
              >
                {trade.pnl !== undefined ? trade.pnl.toFixed(2) : '-'}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  );
}
