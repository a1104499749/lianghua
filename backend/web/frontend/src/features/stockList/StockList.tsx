/**
 * StockList - Stock list component with search and item rendering.
 * Displays watchlist stocks with selection, management, delete confirmation,
 * and quick module selector (P2-12).
 */

import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import RefreshIcon from '@mui/icons-material/Refresh';
import IconButton from '@mui/material/IconButton';
import Tooltip from '@mui/material/Tooltip';
import ShowChartIcon from '@mui/icons-material/ShowChart';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import PsychologyIcon from '@mui/icons-material/Psychology';
import NoteIcon from '@mui/icons-material/Note';
import { COLORS } from '@/config/constants';
import { useStocks } from './useStocks';
import StockSearch from './StockSearch';
import StockCard from './StockCard';
import DeleteStockDialog from '@/features/kline/components/DeleteStockDialog';
import { useStockStore } from '@/stores/useStockStore';
import { useAppStore } from '@/stores/useAppStore';
import type { StockInfo } from '@/types/stock';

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

  const deleteStockDialogOpen = useStockStore((s) => s.deleteStockDialogOpen);
  const deletingStock = useStockStore((s) => s.deletingStock);
  const setDeleteStockDialog = useStockStore((s) => s.setDeleteStockDialog);

  // P2-12: Quick module navigation via app store
  const currentPage = useAppStore((s) => s.currentPage);
  const setCurrentPage = useAppStore((s) => s.setCurrentPage);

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
          filteredStocks.map((stock) => (
            <Box key={stock.code} sx={{ position: 'relative' }}>
              <StockCard
                stock={stock}
                isActive={currentStock?.code === stock.code}
                onClick={() => onStockChange?.(stock)}
                onDelete={() => handleDeleteClick(stock)}
              />
            </Box>
          ))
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

      {/* Footer: Refresh button */}
      <Box
        sx={{
          px: 2,
          py: 1.5,
        }}
      >
        <IconButton
          size="small"
          onClick={() => refetch()}
          sx={{
            width: '100%',
            justifyContent: 'center',
            color: COLORS.textSecondary,
            fontSize: 12,
            gap: 0.5,
            py: 0.5,
            border: `1px solid ${COLORS.borderColor}`,
            borderRadius: 1,
            bgcolor: COLORS.bgCard,
            '&:hover': { bgcolor: '#292e36', color: COLORS.textPrimary },
          }}
        >
          <RefreshIcon sx={{ fontSize: 14 }} />
          <Typography sx={{ fontSize: 12 }}>刷新列表</Typography>
        </IconButton>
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
