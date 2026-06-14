/**
 * TradePanel - Trade records and holdings display with filtering.
 * Two-column layout: LEFT = filter controls, RIGHT = trade records detail.
 * Three views: "交易明细" (trades), "持仓列表" (holdings), "按股票统计" (by stock).
 * Category filter chips visible in the UI for quick filtering.
 *
 * Fixed BUG: category/startDate/endDate changes now trigger applyFilter automatically.
 * v1.1: 首载（数据库为空时）自动同步交易记录
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import Divider from '@mui/material/Divider';
import CircularProgress from '@mui/material/CircularProgress';
import Pagination from '@mui/material/Pagination';
import Alert from '@mui/material/Alert';
import { COLORS } from '@/config/constants';
import { useStockStore } from '@/stores/useStockStore';
import { useTrades, useTradeSummary, useHoldings, useSyncTrades } from '../hooks/useTrades';
import tradeService from '@/services/tradeService';
import type { TradeRecord, HoldingRecord, TradeFilter, ByStockItem, TradeCategory, TradeView } from '@/types/trade';
import TradeFilterComp from './TradeFilter';
import ByStockTable from './ByStockTable';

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
  const [view, setView] = useState<TradeView>('details');
  const { data: tradesData, isLoading: tradesLoading } = useTrades({ pageSize: 50 });
  const { data: summary } = useTradeSummary();
  const { data: holdings, isLoading: holdingsLoading } = useHoldings();
  const syncMutation = useSyncTrades();

  // v1.1: 首载自动同步（数据库为空时从 JSON 文件同步）
  const autoSyncedRef = useRef(false);
  const [autoSyncMessage, setAutoSyncMessage] = useState<string>('');
  useEffect(() => {
    if (autoSyncedRef.current) return;
    if (tradesLoading) return; // 等首次拉取完
    if (!tradesData) return;
    // 数据库为空（无任何交易）→ 触发自动同步
    if (tradesData.trades.length === 0) {
      autoSyncedRef.current = true;
      setAutoSyncMessage('正在从对账单同步交易记录...');
      syncMutation.mutate(undefined, {
        onSuccess: (data: unknown) => {
          const msg = (data as { message?: string })?.message || '同步完成';
          setAutoSyncMessage(`✓ ${msg}`);
          setTimeout(() => setAutoSyncMessage(''), 5000);
        },
        onError: (e: Error) => {
          setAutoSyncMessage(`✗ 自动同步失败: ${e.message}`);
        },
      });
    } else {
      autoSyncedRef.current = true; // 有数据就不需要再尝试
    }
  }, [tradesData, tradesLoading, syncMutation]);

  // Filter state
  const [category, setCategory] = useState<string>('all');
  const [startDate, setStartDate] = useState<string>('');
  const [endDate, setEndDate] = useState<string>('');
  const [page, setPage] = useState(1);
  const [filteredData, setFilteredData] = useState<FilteredTradeResponse | null>(null);
  const [filterLoading, setFilterLoading] = useState(false);
  const [useFilter, setUseFilter] = useState(false);

  // By-stock data state
  const [byStockData, setByStockData] = useState<ByStockItem[]>([]);
  const [byStockLoading, setByStockLoading] = useState(false);

  // Apply filters for trades view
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

  // FIXED: Apply filter whenever params change (including category, startDate, endDate)
  useEffect(() => {
    if (useFilter) {
      applyFilter();
    }
  }, [page, useFilter, category, startDate, endDate]); // Fixed: added category, startDate, endDate

  // Fetch by-stock data when view is 'by_stock'
  const fetchByStockData = useCallback(async () => {
    setByStockLoading(true);
    try {
      const filter: TradeFilter = {};
      if (startDate) filter.start_date = startDate;
      if (endDate) filter.end_date = endDate;
      const result = await tradeService.getSummary(filter);
      setByStockData(result.by_stock || []);
    } catch (err) {
      console.error('[TradePanel] Failed to fetch by-stock data:', err);
      setByStockData([]);
    } finally {
      setByStockLoading(false);
    }
  }, [startDate, endDate]);

  // Trigger fetchByStockData when view changes to 'by_stock'
  useEffect(() => {
    if (view === 'by_stock') {
      fetchByStockData();
    }
  }, [view, fetchByStockData]);

  // Handle filter change from TradeFilter component
  const handleFilterChange = useCallback((newFilter: { category: string; startDate: string; endDate: string }) => {
    setCategory(newFilter.category);
    setStartDate(newFilter.startDate);
    setEndDate(newFilter.endDate);
    setPage(1); // Reset to page 1 when filter changes
  }, []);

  // Handle view detail button click in ByStockTable
  const handleViewDetail = useCallback((code: string) => {
    setCategory('all');
    setStartDate('');
    setEndDate('');
    setPage(1);
    // Switch to trades view with this stock's code
    // Note: we need to set currentStock in the store
    useStockStore.getState().setCurrentStock(code);
    setView('details');
  }, []);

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

      {/* v1.1: 首载自动同步提示 */}
      {autoSyncMessage && (
        <Alert
          severity={autoSyncMessage.startsWith('✓') ? 'success' : autoSyncMessage.startsWith('✗') ? 'warning' : 'info'}
          sx={{ fontSize: 11, py: 0.5 }}
        >
          {autoSyncMessage}
        </Alert>
      )}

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
          <TradeFilterComp
            filter={{ category, startDate, endDate }}
            onFilterChange={handleFilterChange}
            trades={tradesData?.trades || []}
          />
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
              variant={view === 'details' ? 'contained' : 'outlined'}
              onClick={() => setView('details')}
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
            <Button
              size="small"
              variant={view === 'by_stock' ? 'contained' : 'outlined'}
              onClick={() => setView('by_stock')}
              sx={{ flex: 1, fontSize: 11 }}
            >
              按股票统计
            </Button>
          </Box>

          <Divider />

          {/* Details View */}
          {view === 'details' && (
            <>
              {displayLoading ? (
                <Box sx={{ display: 'flex', justifyContent: 'center', py: 3 }}>
                  <CircularProgress size={24} />
                </Box>
              ) : displayTrades.length > 0 ? (
                <>
                  <TradeTable trades={displayTrades} />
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

          {/* By Stock View (NEW) */}
          {view === 'by_stock' && (
            <>
              {byStockLoading ? (
                <Box sx={{ display: 'flex', justifyContent: 'center', py: 3 }}>
                  <CircularProgress size={24} />
                </Box>
              ) : byStockData.length > 0 ? (
                <ByStockTable
                  data={byStockData}
                  onViewDetail={handleViewDetail}
                />
              ) : (
                <EmptyState text="暂无按股票统计数据" />
              )}
            </>
          )}
        </Box>
      </Box>
    </Box>
  );
}

/** Trade table component */
function TradeTable({ trades }: { trades: TradeRecord[] }) {
  return (
    <Box sx={{ flex: 1, overflow: 'auto' }}>
      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 11 }}>
        <thead>
          <tr style={{ borderBottom: '1px solid #3c4048' }}>
            <th style={{ padding: '4px 8px', textAlign: 'left', fontWeight: 600 }}>日期</th>
            <th style={{ padding: '4px 8px', textAlign: 'left', fontWeight: 600 }}>代码</th>
            <th style={{ padding: '4px 8px', textAlign: 'left', fontWeight: 600 }}>类型</th>
            <th style={{ padding: '4px 8px', textAlign: 'right', fontWeight: 600 }}>价格</th>
            <th style={{ padding: '4px 8px', textAlign: 'right', fontWeight: 600 }}>数量</th>
            <th style={{ padding: '4px 8px', textAlign: 'right', fontWeight: 600 }}>金额</th>
          </tr>
        </thead>
        <tbody>
          {trades.map((trade) => (
            <tr key={trade.id} style={{ borderBottom: '1px solid #2a2e36' }}>
              <td style={{ padding: '4px 8px' }}>{trade.settle_date}</td>
              <td style={{ padding: '4px 8px' }}>{trade.code}</td>
              <td style={{ padding: '4px 8px' }}>
                <span style={{
                  fontSize: 10,
                  padding: '2px 6px',
                  borderRadius: 4,
                  backgroundColor: `${getCategoryColor(trade.category)}22`,
                  color: getCategoryColor(trade.category),
                }}>
                  {getCategoryLabel(trade.category, trade.business_type)}
                </span>
              </td>
              <td style={{ padding: '4px 8px', textAlign: 'right', fontFamily: 'monospace' }}>
                {trade.price.toFixed(3)}
              </td>
              <td style={{ padding: '4px 8px', textAlign: 'right', fontFamily: 'monospace' }}>
                {trade.quantity}
              </td>
              <td style={{ padding: '4px 8px', textAlign: 'right', fontFamily: 'monospace' }}>
                {trade.amount.toFixed(2)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Box>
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
    case 'bonus_share': return '#f59e0b';
    case 'ipo': return '#8b5cf6';
    case 'transfer': return '#3b82f6';
    case 'fee': return '#6b7280';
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
