/**
 * StockList - Stock list component with search and item rendering.
 * Displays watchlist stocks with selection, management, delete confirmation,
 * real-time market snapshot prices, and quick module selector.
 *
 * "一键刷新" button behaviour:
 *   1. Refetch stock list from backend (/api/stocks)
 *   2. Fetch real-time market snapshot prices for all stocks
 *   3. Trigger incremental K-line data refresh (only fetches from DB last date to now)
 *   4. After data fetch completes (WS progress "done"), invalidate React Query kline cache
 */

import { useState, useCallback, useEffect, useRef } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import RefreshIcon from '@mui/icons-material/Refresh';
import IconButton from '@mui/material/IconButton';
import Tooltip from '@mui/material/Tooltip';
import LinearProgress from '@mui/material/LinearProgress';
import ShowChartIcon from '@mui/icons-material/ShowChart';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import PsychologyIcon from '@mui/icons-material/Psychology';
import NoteIcon from '@mui/icons-material/Note';
import { useQueryClient } from '@tanstack/react-query';
import { COLORS } from '@/config/constants';
import { useStocks } from './useStocks';
import StockSearch from './StockSearch';
import StockCard from './StockCard';
import DeleteStockDialog from '@/features/kline/components/DeleteStockDialog';
import { useStockStore } from '@/stores/useStockStore';
import { useAppStore } from '@/stores/useAppStore';
import { useWebSocket } from '@/hooks/useWebSocket';
import { apiMarketSnapshotPostApiMarketSnapshotPost, fetchAllStocksApiFetchAllPost } from '@/api/generated';
import type { StockInfo } from '@/types/stock';
import type { MarketSnapshotItem } from '@/types/trade';

interface StockListProps {
  currentStock?: StockInfo;
  onStockChange?: (stock: StockInfo) => void;
}

/**
 * P2-12: Quick module definitions.
 * Each maps to a RightPanel tab value.
 */
interface QuickModule {
  label: string;
  tabValue: string;
  icon: React.ReactNode;
}

const QUICK_MODULES: QuickModule[] = [
  { label: 'K线', tabValue: 'indicators', icon: <ShowChartIcon sx={{ fontSize: 18 }} /> },
  { label: '回测', tabValue: 'backtest', icon: <TrendingUpIcon sx={{ fontSize: 18 }} /> },
  { label: '策略', tabValue: 'strategy', icon: <PsychologyIcon sx={{ fontSize: 18 }} /> },
  { label: '笔记', tabValue: 'notes', icon: <NoteIcon sx={{ fontSize: 18 }} /> },
];

const StockList: React.FC<StockListProps> = ({ currentStock, onStockChange }) => {
  const {
    filteredStocks,
    isLoading,
    searchQuery,
    setSearchQuery,
    searchResults,
    isSearching,
    addStock,
    removeStock,
    refetch,
  } = useStocks();

  const queryClient = useQueryClient();
  const { subscribeByTaskId } = useWebSocket();
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [refreshMsg, setRefreshMsg] = useState('');

  // Real-time price snapshots: code -> snapshot data
  const [priceMap, setPriceMap] = useState<Map<string, MarketSnapshotItem>>(new Map());
  const snapshotFetchingRef = useRef(false);

  const deleteStockDialogOpen = useStockStore((s) => s.deleteStockDialogOpen);
  const deletingStock = useStockStore((s) => s.deletingStock);
  const setDeleteStockDialog = useStockStore((s) => s.setDeleteStockDialog);

  // P2-12: Quick module navigation via app store
  const currentPage = useAppStore((s) => s.currentPage);
  const setCurrentPage = useAppStore((s) => s.setCurrentPage);

  /**
   * Fetch market snapshot for all stocks in the list.
   * Updates the priceMap state with real-time prices.
   */
  const fetchSnapshots = useCallback(async (stocks: StockInfo[]) => {
    if (stocks.length === 0 || snapshotFetchingRef.current) return;
    snapshotFetchingRef.current = true;
    try {
      const codes = stocks.map((s) => s.code);
      // API supports up to 400 codes per call
      const batchSize = 400;
      const allSnapshots: MarketSnapshotItem[] = [];
      for (let i = 0; i < codes.length; i += batchSize) {
        const batch = codes.slice(i, i + batchSize);
        // 或val 函数式调用 (POST /api/market_snapshot)
        const resp = await apiMarketSnapshotPostApiMarketSnapshotPost({
          code_list: batch,
          codes: batch,
        });
        const snapshots = (resp as unknown as MarketSnapshotItem[]) ?? [];
        allSnapshots.push(...snapshots);
      }
      const newMap = new Map<string, MarketSnapshotItem>();
      for (const item of allSnapshots) {
        newMap.set(item.code, item);
      }
      setPriceMap(newMap);
    } catch (err) {
      console.warn('[StockList] Market snapshot fetch failed:', err);
    } finally {
      snapshotFetchingRef.current = false;
    }
  }, []);

  // Fetch snapshots when stock list changes (initial load + refetch)
  useEffect(() => {
    if (!isLoading && filteredStocks.length > 0) {
      fetchSnapshots(filteredStocks);
    }
  }, [filteredStocks, isLoading, fetchSnapshots]);

  const handleSelectFromSearch = (stock: StockInfo) => {
    addStock(stock);
    onStockChange?.(stock);
  };

  const handleDeleteClick = (stock: StockInfo) => {
    setDeleteStockDialog(true, stock);
  };

  const handleDeleteConfirm = () => {
    if (deletingStock) {
      removeStock(deletingStock.code);
      setDeleteStockDialog(false);
    }
  };

  const handleDeleteCancel = () => {
    setDeleteStockDialog(false);
  };

  const handleModuleClick = (tabValue: string) => {
    setCurrentPage(tabValue);
  };

  /**
   * "一键刷新" — refresh stock list + real-time prices + incremental K-line data.
   *
   * Flow:
   *  1. Refetch stock list from backend (sync)
   *  2. Fetch real-time market snapshot prices for all stocks
   *  3. Trigger incremental K-line data refresh (from DB last date to now)
   *  4. Subscribe to WS task_id="data_fetch" — when status="done",
   *     invalidate all kline React Query caches so charts auto-reload.
   */
  const handleRefreshAll = useCallback(async () => {
    if (isRefreshing) return;
    setIsRefreshing(true);
    setRefreshMsg('刷新股票列表中...');

    try {
      // Step 1: Refetch stock list (await to ensure list is up to date)
      await refetch();

      // Step 2: Fetch real-time prices via market snapshot
      setRefreshMsg('获取实时行情...');
      await fetchSnapshots(filteredStocks);

      // Step 3: Incremental K-line data refresh
      setRefreshMsg('正在刷新K线数据...');

      // Subscribe to the background task's progress events
      const unsub = subscribeByTaskId('data_fetch', (data) => {
        const progress = data as { status?: string; detail?: string };
        if (progress.detail) {
          setRefreshMsg(progress.detail);
        }
        if (progress.status === 'done' || progress.status === 'error' || progress.status === 'cancelled') {
          // Step 4: Invalidate kline caches so charts reload fresh data
          queryClient.invalidateQueries({ queryKey: ['kline'] });
          // Also refresh snapshot prices after data fetch completes
          fetchSnapshots(filteredStocks);
          setIsRefreshing(false);
          setRefreshMsg('');
          unsub();
        }
      });

      // Trigger fetch_all with incremental mode (backend handles gap-filling)
      // Include long-period types since they always need full-history refresh
      // 或val 函数式调用 (POST /api/fetch_all)
      await fetchAllStocksApiFetchAllPost({
        klineTypes: ['K_DAY', 'K_WEEK', 'K_MON', 'K_QUARTER', 'K_YEAR'],
        kline_types: ['K_DAY', 'K_WEEK', 'K_MON', 'K_QUARTER', 'K_YEAR'],
        skipRecentHours: 4,
        skip_recent_hours: 4,
      });
    } catch (err) {
      console.error('[StockList] Refresh error:', err);
      // Fallback: still invalidate kline caches to show latest DB data
      queryClient.invalidateQueries({ queryKey: ['kline'] });
      setIsRefreshing(false);
      setRefreshMsg('');
    }
  }, [isRefreshing, refetch, filteredStocks, fetchSnapshots, subscribeByTaskId, queryClient]);

  return (
    <Box sx={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
      {/* Search input */}
      <StockSearch
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        searchResults={searchResults}
        isSearching={isSearching}
        onSelect={handleSelectFromSearch}
      />

      {/* Stock list */}
      <Box sx={{ flex: 1, overflowY: 'auto', py: 1 }}>
        {isLoading && filteredStocks.length === 0 ? (
          <Box sx={{ p: 2, textAlign: 'center', color: COLORS.textMuted, fontSize: 13 }}>
            加载中...
          </Box>
        ) : filteredStocks.length === 0 ? (
          <Box sx={{ p: 2, textAlign: 'center', color: COLORS.textMuted, fontSize: 13 }}>
            暂无股票，请搜索添加
          </Box>
        ) : (
          filteredStocks.map((stock) => {
            const snap = priceMap.get(stock.code);
            return (
              <Box key={stock.code} sx={{ position: 'relative' }}>
                <StockCard
                  stock={stock}
                  isActive={currentStock?.code === stock.code}
                  onClick={() => onStockChange?.(stock)}
                  onDelete={() => handleDeleteClick(stock)}
                  realPrice={snap?.price}
                  realChangePercent={snap?.changePercent}
                />
              </Box>
            );
          })
        )}
      </Box>

      {/* P2-12: Quick module selector */}
      <Box
        sx={{
          px: 2,
          pb: 0.5,
          borderTop: `1px solid ${COLORS.borderColor}`,
        }}
      >
        <Typography
          sx={{
            fontSize: 10,
            color: COLORS.textMuted,
            mb: 0.75,
            mt: 1,
            fontWeight: 500,
          }}
        >
          快捷模块
        </Typography>
        <Box sx={{ display: 'flex', gap: 0.5, justifyContent: 'space-between' }}>
          {QUICK_MODULES.map((mod) => {
            const isActive = currentPage === mod.tabValue;
            return (
              <Tooltip key={mod.tabValue} title={mod.label} arrow placement="top">
                <IconButton
                  size="small"
                  onClick={() => handleModuleClick(mod.tabValue)}
                  sx={{
                    width: 36,
                    height: 36,
                    borderRadius: 1,
                    color: isActive ? COLORS.textPrimary : COLORS.textMuted,
                    bgcolor: isActive ? `${COLORS.accentPrimary}20` : COLORS.bgCard,
                    border: `1px solid ${isActive ? COLORS.accentPrimary : COLORS.borderColor}`,
                    transition: 'all 0.15s',
                    '&:hover': {
                      bgcolor: isActive ? `${COLORS.accentPrimary}30` : '#292e36',
                      color: COLORS.textPrimary,
                      borderColor: COLORS.accentPrimary,
                    },
                  }}
                >
                  {mod.icon}
                </IconButton>
              </Tooltip>
            );
          })}
        </Box>
      </Box>

      {/* Footer: refresh button — refreshes stock list + prices + K-line data */}
      <Box
        sx={{
          px: 2,
          py: 1.5,
        }}
      >
        <IconButton
          size="small"
          onClick={handleRefreshAll}
          disabled={isRefreshing}
          sx={{
            width: '100%',
            justifyContent: 'center',
            color: isRefreshing ? COLORS.accentPrimary : COLORS.textSecondary,
            fontSize: 12,
            gap: 0.5,
            py: 0.5,
            border: `1px solid ${isRefreshing ? COLORS.accentPrimary : COLORS.borderColor}`,
            borderRadius: 1,
            bgcolor: COLORS.bgCard,
            '&:hover': { bgcolor: '#292e36', color: COLORS.textPrimary },
            '&.Mui-disabled': { bgcolor: COLORS.bgCard, color: COLORS.textMuted },
          }}
        >
          <RefreshIcon sx={{
            fontSize: 14,
            animation: isRefreshing ? 'spin 1.5s linear infinite' : 'none',
            '@keyframes spin': { '100%': { transform: 'rotate(360deg)' } },
          }} />
          <Typography sx={{ fontSize: 12 }}>
            {isRefreshing ? (refreshMsg || '刷新中...') : '一键刷新'}
          </Typography>
        </IconButton>
        {isRefreshing && (
          <LinearProgress
            variant="indeterminate"
            sx={{
              height: 2,
              mt: 0.5,
              borderRadius: 1,
              bgcolor: COLORS.bgCard,
              '& .MuiLinearProgress-bar': { bgcolor: COLORS.accentPrimary },
            }}
          />
        )}
      </Box>

      {/* Delete confirmation dialog */}
      <DeleteStockDialog
        open={deleteStockDialogOpen}
        code={deletingStock?.code ?? ''}
        name={deletingStock?.name ?? ''}
        onConfirm={handleDeleteConfirm}
        onCancel={handleDeleteCancel}
      />
    </Box>
  );
};

export default StockList;
