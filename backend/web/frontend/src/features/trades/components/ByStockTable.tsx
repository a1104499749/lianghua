/**
 * ByStockTable - Table showing trade statistics grouped by stock.
 *
 * Features:
 * - Columns: 代码, 名称, 交易次数, 买入金额, 卖出金额, 净额, 操作
 * - "查看明细" button: view trade details for this stock
 * - "K线叠加" button: disabled (future feature)
 */

import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Table from '@mui/material/Table';
import TableBody from '@mui/material/TableBody';
import TableCell from '@mui/material/TableCell';
import TableContainer from '@mui/material/TableContainer';
import TableHead from '@mui/material/TableHead';
import TableRow from '@mui/material/TableRow';
import Button from '@mui/material/Button';
import Tooltip from '@mui/material/Tooltip';
import { COLORS } from '@/config/constants';
import type { ByStockItem } from '@/types/trade';

interface ByStockTableProps {
  /** Data array: trade statistics by stock */
  data: ByStockItem[];
  /** Callback when user clicks "查看明细" */
  onViewDetail: (code: string) => void;
  /** Callback when user clicks "K线叠加" (future) */
  onViewKline?: (code: string) => void;
}

/**
 * Table component for displaying trade statistics grouped by stock.
 *
 * @param props - Component props
 * @returns React component
 */
export function ByStockTable({ data, onViewDetail, onViewKline }: ByStockTableProps) {
  return (
    <TableContainer sx={{ flex: 1, overflow: 'auto' }}>
      <Table size="small" stickyHeader>
        <TableHead>
          <TableRow>
            <TableCell sx={{ py: 0.5, fontSize: 11, fontWeight: 600 }}>代码</TableCell>
            <TableCell sx={{ py: 0.5, fontSize: 11, fontWeight: 600 }}>名称</TableCell>
            <TableCell sx={{ py: 0.5, fontSize: 11, fontWeight: 600 }} align="right">交易次数</TableCell>
            <TableCell sx={{ py: 0.5, fontSize: 11, fontWeight: 600 }} align="right">买入金额</TableCell>
            <TableCell sx={{ py: 0.5, fontSize: 11, fontWeight: 600 }} align="right">卖出金额</TableCell>
            <TableCell sx={{ py: 0.5, fontSize: 11, fontWeight: 600 }} align="right">净额</TableCell>
            <TableCell sx={{ py: 0.5, fontSize: 11, fontWeight: 600 }} align="center">操作</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {data.length === 0 ? (
            <TableRow>
              <TableCell colSpan={7} align="center" sx={{ py: 3, color: COLORS.textMuted }}>
                暂无数据
              </TableCell>
            </TableRow>
          ) : (
            data.map((item) => (
              <TableRow key={item.code} hover>
                <TableCell sx={{ py: 0.5, fontSize: 11, fontFamily: 'monospace' }}>
                  {item.code}
                </TableCell>
                <TableCell sx={{ py: 0.5, fontSize: 11 }}>
                  {item.name}
                </TableCell>
                <TableCell sx={{ py: 0.5, fontSize: 11 }} align="right">
                  {item.trade_count}
                </TableCell>
                <TableCell sx={{ py: 0.5, fontSize: 11, color: COLORS.colorUp }} align="right">
                  {item.buy_amount.toFixed(2)}
                </TableCell>
                <TableCell sx={{ py: 0.5, fontSize: 11, color: COLORS.colorDown }} align="right">
                  {item.sell_amount.toFixed(2)}
                </TableCell>
                <TableCell
                  sx={{
                    py: 0.5,
                    fontSize: 11,
                    color: item.net_amount >= 0 ? COLORS.colorUp : COLORS.colorDown,
                    fontWeight: 600,
                  }}
                  align="right"
                >
                  {item.net_amount >= 0 ? '+' : ''}{item.net_amount.toFixed(2)}
                </TableCell>
                <TableCell align="center" sx={{ py: 0.5 }}>
                  <Box sx={{ display: 'flex', gap: 0.5, justifyContent: 'center' }}>
                    <Button
                      size="small"
                      variant="outlined"
                      onClick={() => onViewDetail(item.code)}
                      sx={{ fontSize: 10, py: 0.25, minWidth: 48, height: 24 }}
                    >
                      查看明细
                    </Button>
                    <Tooltip title="即将推出" placement="top">
                      <span>
                        <Button
                          size="small"
                          variant="outlined"
                          disabled
                          onClick={() => onViewKline?.(item.code)}
                          sx={{ fontSize: 10, py: 0.25, minWidth: 48, height: 24 }}
                        >
                          K线叠加
                        </Button>
                      </span>
                    </Tooltip>
                  </Box>
                </TableCell>
              </TableRow>
            ))
          )}
        </TableBody>
      </Table>
    </TableContainer>
  );
}

export default ByStockTable;
