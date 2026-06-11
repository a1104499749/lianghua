/**
 * TradePanel - Trade records and holdings display with filtering.
 * Two-column layout: LEFT = filter controls, RIGHT = trade records detail.
 * Category filter chips visible in the UI for quick filtering.
 *
 * TODO: 替换为真实 API 后端就绪后移除 mock 数据
 */

import { useState, useEffect, useCallback } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import Divider from '@mui/material/Divider';
import Chip from '@mui/material/Chip';
import CircularProgress from '@mui/material/CircularProgress';
import Table from '@mui/material/Table';
import TableBody from '@mui/material/TableBody';
import TableCell from '@mui/material/TableCell';
import TableContainer from '@mui/material/TableContainer';
import TableHead from '@mui/material/TableHead';
import TableRow from '@mui/material/TableRow';
import TextField from '@mui/material/TextField';
import Pagination from '@mui/material/Pagination';
import { COLORS } from '@/config/constants';
import { useStockStore } from '@/stores/useStockStore';
import { useTrades, useTradeSummary, useHoldings, useSyncTrades } from '../hooks/useTrades';
import tradeService from '@/services/tradeService';
import type { TradeRecord, HoldingRecord, TradeFilter, TradeCategory } from '@/types/trade';

const PAGE_SIZE = 20;

/** Category filter options for the left panel chips */
const CATEGORY_OPTIONS: { value: string; label: string }[] = [
  { value: 'all', label: '全部' },
  { value: 'stock_buy', label: '买入' },
  { value: 'stock_sell', label: '卖出' },
  { value: 'dividend', label: '分红/利息' },
  { value: 'bonus_share', label: '红股' },
  { value: 'ipo', label: '新股/打新' },
  { value: 'transfer', label: '转账' },
  { value: 'fee', label: '费用' },
];

export interface FilteredTradeResponse {
  code?: string;
  total: number;
  page: number;
  pageSize: number;
  trades: TradeRecord[];
}

export default function TradePanel() {
  const currentStock = useStockStore((s) => s.currentStock);
  const [view, setView] = useState<'trades' | 'holdings'>('trades');
  const { data: tradesData, isLoading: tradesLoading } = useTrades({ pageSize: 50 });
  const { data: summary } = useTradeSummary();
  const { data: holdings, isLoading: holdingsLoading } = useHoldings();
  const syncMutation = useSyncTrades();

  // Filter state
  const [category, setCategory] = useState<string>('all');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [page, setPage] = useState(1);
  const [filteredData, setFilteredData] = useState<FilteredTradeResponse | null>(null);
  const [filterLoading, setFilterLoading] = useState(false);
  const [useFilter, setUseFilter] = useState(false);

  // Apply filters
  const applyFilter = useCallback(async () => {
    if (!currentStock) return;
    setUseFilter(true);
    setFilterLoading(true);
    try {
      const filter: TradeFilter = {
        code: currentStock,
        page,
        pageSize: PAGE_SIZE,
      };
      // Derive direction from category when it's a buy/sell type
      if (category === 'stock_buy') {
        filter.direction = 'buy';
      } else if (category === 'stock_sell') {
        filter.direction = 'sell';
      }
      if (startDate) filter.start_date = startDate;
      if (endDate) filter.end_date = endDate;
      const result = await tradeService.getTrades(filter);

      // Client-side category filtering for non-direction categories
      let trades = result.trades;
      if (category && category !== 'all' && category !== 'stock_buy' && category !== 'stock_sell') {
        trades = trades.filter((t) => t.category === category);
      }

      setFilteredData({
        ...result,
        trades,
        total: trades.length,
      });
    } catch {
      setFilteredData(null);
    } finally {
      setFilterLoading(false);
    }
  }, [currentStock, category, startDate, endDate, page]);

  // Apply filter whenever params change
  useEffect(() => {
    if (useFilter) {
      applyFilter();
    }
  }, [page, useFilter]); // eslint-disable-line react-hooks/exhaustive-deps

  // Display data: use filtered if active, otherwise fallback to React Query data
  const displayTrades = useFilter && filteredData
    ? filteredData.trades
    : tradesData?.trades ?? [];
  const totalPages = useFilter && filteredData
    ? Math.ceil(filteredData.total / PAGE_SIZE)
    : 1;
  const displayLoading = useFilter ? filterLoading : tradesLoading;

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5, height: '100%' }}>
      {/* Header */}
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexShrink: 0 }}>
        <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
          交易记录
        </Typography>
        <Button
          size="small"
          onClick={() => syncMutation.mutate()}
          disabled={syncMutation.isPending}
          startIcon={syncMutation.isPending ? <CircularProgress size={14} /> : null}
          sx={{ fontSize: 11 }}
        >
          同步
        </Button>
      </Box>

      {/* Two-column layout: LEFT = filters, RIGHT = records */}
      <Box sx={{ display: 'flex', gap: 2, flex: 1, minHeight: 0, overflow: 'hidden' }}>
        {/* LEFT: Filter panel (narrow ~180px) */}
        <Box
          sx={{
            width: 180,
            flexShrink: 0,
            display: 'flex',
            flexDirection: 'column',
            gap: 1.5,
            borderRight: `1px solid ${COLORS.borderColor}`,
            pr: 2,
            overflow: 'auto',
          }}
        >
          {/* Category filter as vertical chips */}
          <Typography sx={{ fontSize: 11, fontWeight: 600, color: COLORS.textSecondary }}>
            交易分类
          </Typography>
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
            {CATEGORY_OPTIONS.map((opt) => (
              <Chip
                key={opt.value}
                label={opt.label}
                size="small"
                variant={category === opt.value ? 'filled' : 'outlined'}
                onClick={() => { setCategory(opt.value); setPage(1); }}
                sx={{
                  justifyContent: 'flex-start',
                  fontSize: 11,
                  height: 26,
                  bgcolor: category === opt.value ? `${COLORS.accentPrimary}30` : 'transparent',
                  color: category === opt.value ? COLORS.accentPrimary : COLORS.textSecondary,
                  borderColor: COLORS.borderColor,
                  '&:hover': { bgcolor: `${COLORS.accentPrimary}15` },
                }}
              />
            ))}
          </Box>

          {/* Date range */}
          <Typography sx={{ fontSize: 11, fontWeight: 600, color: COLORS.textSecondary, mt: 1 }}>
            日期范围
          </Typography>
          <TextField
            size="small"
            type="date"
            label="开始"
            value={startDate}
            onChange={(e) => { setStartDate(e.target.value); setPage(1); }}
            InputLabelProps={{ shrink: true, sx: { fontSize: 10 } }}
            inputProps={{ sx: { fontSize: 11 } }}
            sx={{ '& .MuiOutlinedInput-notchedOutline': { borderColor: COLORS.borderColor } }}
          />
          <TextField
            size="small"
            type="date"
            label="结束"
            value={endDate}
            onChange={(e) => { setEndDate(e.target.value); setPage(1); }}
            InputLabelProps={{ shrink: true, sx: { fontSize: 10 } }}
            inputProps={{ sx: { fontSize: 11 } }}
            sx={{ '& .MuiOutlinedInput-notchedOutline': { borderColor: COLORS.borderColor } }}
          />
          <Button
            size="small"
            variant="outlined"
            onClick={applyFilter}
            sx={{ fontSize: 10, textTransform: 'none', py: 0.5, minWidth: 48, height: 32 }}
          >
            筛选
          </Button>
        </Box>

        {/* RIGHT: Trade records detail */}
        <Box sx={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 1, overflow: 'hidden' }}>
          {/* Summary cards */}
          {summary && (
            <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 1, flexShrink: 0 }}>
              <SummaryCard label="总交易" value={String(summary.total_count)} />
              <SummaryCard label="买入" value={String(summary.buy_count)} color={COLORS.colorUp} />
              <SummaryCard label="卖出" value={String(summary.sell_count)} color={COLORS.colorDown} />
            </Box>
          )}

          {/* View Toggle */}
          <Box sx={{ display: 'flex', gap: 1, flexShrink: 0 }}>
            <Button
              size="small"
              variant={view === 'trades' ? 'contained' : 'outlined'}
              onClick={() => setView('trades')}
              sx={{ flex: 1, fontSize: 11 }}
            >
              交易明细
            </Button>
            <Button
              size="small"
              variant={view === 'holdings' ? 'contained' : 'outlined'}
              onClick={() => setView('holdings')}
              sx={{ flex: 1, fontSize: 11 }}
            >
              持仓列表
            </Button>
          </Box>

          <Divider />

          {/* Trades View */}
          {view === 'trades' && (
            <>
              {displayLoading ? (
                <Box sx={{ display: 'flex', justifyContent: 'center', py: 3 }}>
                  <CircularProgress size={24} />
                </Box>
              ) : displayTrades.length > 0 ? (
                <>
                  <TableContainer sx={{ flex: 1, overflow: 'auto' }}>
                    <Table size="small" stickyHeader>
                      <TableHead>
                        <TableRow>
                          <TableCell sx={{ py: 0.5, fontSize: 11 }}>日期</TableCell>
                          <TableCell sx={{ py: 0.5, fontSize: 11 }}>代码</TableCell>
                          <TableCell sx={{ py: 0.5, fontSize: 11 }}>类型</TableCell>
                          <TableCell sx={{ py: 0.5, fontSize: 11 }} align="right">价格</TableCell>
                          <TableCell sx={{ py: 0.5, fontSize: 11 }} align="right">数量</TableCell>
                          <TableCell sx={{ py: 0.5, fontSize: 11 }} align="right">金额</TableCell>
                        </TableRow>
                      </TableHead>
                      <TableBody>
                        {displayTrades.map((trade) => (
                          <TradeRow key={trade.id} trade={trade} />
                        ))}
                      </TableBody>
                    </Table>
                  </TableContainer>
                  {totalPages > 1 && (
                    <Pagination
                      count={totalPages}
                      page={page}
                      onChange={(_, v) => setPage(v)}
                      size="small"
                      sx={{
                        display: 'flex',
                        justifyContent: 'center',
                        flexShrink: 0,
                        '& .MuiPaginationItem-root': { fontSize: 11, color: COLORS.textSecondary },
                      }}
                    />
                  )}
                </>
              ) : (
                <EmptyState text="暂无交易记录" />
              )}
            </>
          )}

          {/* Holdings View */}
          {view === 'holdings' && (
            <>
              {holdingsLoading ? (
                <Box sx={{ display: 'flex', justifyContent: 'center', py: 3 }}>
                  <CircularProgress size={24} />
                </Box>
              ) : holdings && holdings.length > 0 ? (
                <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5, overflow: 'auto', flex: 1 }}>
                  {holdings.map((h) => (
                    <HoldingCard key={h.code} holding={h} />
                  ))}
                </Box>
              ) : (
                <EmptyState text="暂无持仓记录" />
              )}
            </>
          )}
        </Box>
      </Box>
    </Box>
  );
}

function TradeRow({ trade }: { trade: TradeRecord }) {
  const categoryLabel = getCategoryLabel(trade.category, trade.business_type);
  const categoryColor = getCategoryColor(trade.category);
  
  return (
    <TableRow hover>
      <TableCell sx={{ py: 0.5, fontSize: 11 }}>{trade.settle_date}</TableCell>
      <TableCell sx={{ py: 0.5, fontSize: 11 }}>{trade.code}</TableCell>
      <TableCell sx={{ py: 0.5 }}>
        <Chip
          label={categoryLabel}
          size="small"
          sx={{
            height: 18,
            fontSize: 10,
            bgcolor: `${categoryColor}22`,
            color: categoryColor,
          }}
        />
      </TableCell>
      <TableCell sx={{ py: 0.5, fontSize: 11 }} align="right">
        {trade.price.toFixed(3)}
      </TableCell>
      <TableCell sx={{ py: 0.5, fontSize: 11 }} align="right">
        {trade.quantity}
      </TableCell>
      <TableCell sx={{ py: 0.5, fontSize: 11 }} align="right">
        {trade.amount.toFixed(2)}
      </TableCell>
    </TableRow>
  );
}

function getCategoryLabel(category: TradeCategory, businessType: string): string {
  switch (category) {
    case 'stock_buy': return '买入';
    case 'stock_sell': return '卖出';
    case 'dividend': return '分红';
    case 'bonus_share': return '红股';
    case 'ipo': return '打新';
    case 'transfer': return '转账';
    case 'fee': return '费用';
    default: return businessType || '其他';
  }
}

function getCategoryColor(category: TradeCategory): string {
  switch (category) {
    case 'stock_buy': return COLORS.colorUp;
    case 'stock_sell': return COLORS.colorDown;
    case 'dividend':
    case 'bonus_share': return '#f59e0b'; // amber
    case 'ipo': return '#8b5cf6'; // purple
    case 'transfer': return '#3b82f6'; // blue
    case 'fee': return '#6b7280'; // gray
    default: return COLORS.textMuted;
  }
}

function HoldingCard({ holding }: { holding: HoldingRecord }) {
  const pnlColor = holding.unrealized_pnl >= 0 ? COLORS.colorUp : COLORS.colorDown;
  return (
    <Box
      sx={{
        p: 1.5,
        borderRadius: 1,
        bgcolor: COLORS.bgCard,
        display: 'flex',
        flexDirection: 'column',
        gap: 0.5,
      }}
    >
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Box>
          <Typography variant="body2" sx={{ fontSize: 12, fontWeight: 500 }}>
            {holding.code}
          </Typography>
          <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
            {holding.name}
          </Typography>
        </Box>
        <Box sx={{ textAlign: 'right' }}>
          <Typography variant="body2" sx={{ fontSize: 12, fontWeight: 500 }}>
            {holding.current_price.toFixed(2)}
          </Typography>
          <Typography variant="caption" sx={{ color: pnlColor, fontSize: 10 }}>
            {holding.unrealized_pnl >= 0 ? '+' : ''}{holding.unrealized_pnl_pct.toFixed(2)}%
          </Typography>
        </Box>
      </Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', mt: 0.5 }}>
        <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
          数量: {holding.quantity}
        </Typography>
        <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
          成本: {holding.avg_cost.toFixed(3)}
        </Typography>
        <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
          市值: {formatMoney(holding.market_value)}
        </Typography>
      </Box>
    </Box>
  );
}

function SummaryCard({ label, value, color }: { label: string; value: string; color?: string }) {
  return (
    <Box sx={{ p: 0.75, borderRadius: 1, bgcolor: COLORS.bgCard, textAlign: 'center' }}>
      <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, display: 'block' }}>
        {label}
      </Typography>
      <Typography variant="body2" sx={{ fontWeight: 600, fontSize: 13, color: color ?? COLORS.textPrimary }}>
        {value}
      </Typography>
    </Box>
  );
}

function EmptyState({ text }: { text: string }) {
  return (
    <Box sx={{ textAlign: 'center', py: 3 }}>
      <Typography variant="body2" sx={{ color: COLORS.textMuted }}>
        {text}
      </Typography>
    </Box>
  );
}

function formatMoney(v: number): string {
  if (Math.abs(v) >= 1e8) return `${(v / 1e8).toFixed(2)}亿`;
  if (Math.abs(v) >= 1e4) return `${(v / 1e4).toFixed(2)}万`;
  return v.toFixed(2);
}
