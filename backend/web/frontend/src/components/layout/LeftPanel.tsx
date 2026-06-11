/**
 * LeftPanel - Stock list + search + OHLCV snapshot + 9-module navigation.
 * Width: 240px.
 *
 * Structure:
 *   - StockList (search + stock cards, collapsible, max 20 stocks visible)
 *   - OHLCV snapshot for active stock
 *   - 9 functional module navigation items
 */

import { useState, useEffect, useCallback } from 'react';
import Box from '@mui/material/Box';
import List from '@mui/material/List';
import ListItem from '@mui/material/ListItem';
import ListItemIcon from '@mui/material/ListItemIcon';
import ListItemText from '@mui/material/ListItemText';
import Divider from '@mui/material/Divider';
import Typography from '@mui/material/Typography';
import IconButton from '@mui/material/IconButton';
import ExpandLessIcon from '@mui/icons-material/ExpandLess';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import { useQuery } from '@tanstack/react-query';
import { LAYOUT, COLORS } from '@/config/constants';
import StockList from '@/features/stockList/StockList';
import { useStockStore } from '@/stores/useStockStore';
import { useAppStore } from '@/stores/useAppStore';
import { klineService } from '@/services/klineService';
import type { StockInfo } from '@/types/stock';
import {
  TrendingUp,
  BarChart,
  WarningAmber,
  PieChart,
  Shield,
  Calculate,
  WorkOutline,
  Dashboard,
  AccountBalance,
} from '@mui/icons-material';

/** 9 functional module navigation items (per UI布局.md §3.4) */
const MODULES = [
  { id: 'indicators', label: 'K线分析', icon: TrendingUp },
  { id: 'backtest', label: '策略回测', icon: BarChart },
  { id: 'alerts', label: '预警系统', icon: WarningAmber },
  { id: 'stats', label: '统计分析', icon: PieChart },
  { id: 'risk', label: '风险管理', icon: Shield },
  { id: 'factor', label: '因子分析', icon: Calculate },
  { id: 'trades', label: '交易记录', icon: WorkOutline },
  { id: 'dashboard', label: '仪表盘', icon: Dashboard },
  { id: 'finance', label: '财务数据', icon: AccountBalance },
] as const;

export default function LeftPanel() {
  const currentStock = useStockStore((s) => s.currentStock);
  const setCurrentStock = useStockStore((s) => s.setCurrentStock);
  const currentPeriod = useStockStore((s) => s.currentPeriod);
  const currentPage = useAppStore((s) => s.currentPage);
  const setCurrentPage = useAppStore((s) => s.setCurrentPage);
  const [stockListExpanded, setStockListExpanded] = useState(true);

  const toggleStockList = useCallback(() => {
    setStockListExpanded((v) => !v);
  }, []);

  // Fetch stock list for auto-select
  const { data: apiStocks = [] } = useQuery<StockInfo[], Error>({
    queryKey: ['stocks'],
    queryFn: () => klineService.getStocks(),
    staleTime: 300_000,
  });

  // Auto-select first stock when none is selected
  useEffect(() => {
    if (!currentStock && apiStocks.length > 0) {
      setCurrentStock(apiStocks[0].code);
    }
  }, [currentStock, apiStocks, setCurrentStock]);

  // Fetch OHLCV data for the active stock
  const { data: klineData } = useQuery({
    queryKey: ['kline-ohlcv', currentStock, currentPeriod],
    queryFn: () => klineService.getKLine(currentStock!, { type: currentPeriod, limit: 1 }),
    enabled: !!currentStock,
    staleTime: 30_000,
  });

  const latestBar = Array.isArray(klineData) && klineData.length > 0 ? klineData[klineData.length - 1] : null;

  const handleStockChange = (stock: StockInfo) => {
    setCurrentStock(stock.code);
  };

  const activeStock: StockInfo | undefined = currentStock
    ? apiStocks.find((s) => s.code === currentStock) ?? {
        code: currentStock,
        name: currentStock,
        market: currentStock.split('.')[0] as StockInfo['market'],
      }
    : undefined;

  const formatPrice = (v: number | undefined): string =>
    v !== undefined ? v.toFixed(2) : '-';

  const priceColor = (v: number | undefined, ref: number | undefined): string => {
    if (v === undefined || ref === undefined) return COLORS.textSecondary;
    return v >= ref ? COLORS.colorUp : COLORS.colorDown;
  };

  return (
    <Box
      component="aside"
      sx={{
        width: LAYOUT.leftPanelWidth,
        minWidth: LAYOUT.leftPanelWidth,
        bgcolor: 'background.paper',
        borderRight: `1px solid ${COLORS.borderColor}`,
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
        flexShrink: 0,
      }}
    >
      {/* Stock list section - collapsible, max 20 stocks (~28px each + header) */}
      <Box sx={{ flexShrink: 0 }}>
        {/* Collapse toggle header */}
        <Box
          onClick={toggleStockList}
          sx={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            px: 1.5,
            py: 0.75,
            cursor: 'pointer',
            bgcolor: COLORS.bgSecondary,
            borderBottom: `1px solid ${COLORS.borderColor}`,
            '&:hover': { bgcolor: `${COLORS.accentPrimary}08` },
            transition: 'background-color 0.15s',
          }}
        >
          <Typography sx={{ fontSize: 11, fontWeight: 600, color: COLORS.textSecondary }}>
            自选股
          </Typography>
          <IconButton size="small" sx={{ color: COLORS.textMuted, p: 0 }}>
            {stockListExpanded ? (
              <ExpandLessIcon sx={{ fontSize: 16 }} />
            ) : (
              <ExpandMoreIcon sx={{ fontSize: 16 }} />
            )}
          </IconButton>
        </Box>

        {/* Stock list with max height for ~20 stocks */}
        {stockListExpanded && (
          <Box
            sx={{
              maxHeight: 'calc(28px * 20 + 40px)',
              overflow: 'auto',
              display: 'flex',
              flexDirection: 'column',
            }}
          >
            <StockList currentStock={activeStock} onStockChange={handleStockChange} />
          </Box>
        )}
      </Box>

      {/* OHLCV snapshot for active stock */}
      {latestBar && currentStock && (
        <Box
          sx={{
            mx: 1,
            mt: 0.5,
            mb: 0.5,
            p: 1,
            borderRadius: 1,
            bgcolor: COLORS.bgCard,
            border: `1px solid ${COLORS.borderColor}`,
            flexShrink: 0,
          }}
        >
          <Typography sx={{ fontSize: 10, color: COLORS.textMuted, mb: 0.5 }}>
            {currentStock} 最新行情
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '2px 8px' }}>
            <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
              <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>开</Typography>
              <Typography sx={{ fontSize: 10, color: priceColor(latestBar.open, latestBar.close), fontFamily: 'monospace' }}>
                {formatPrice(latestBar.open)}
              </Typography>
            </Box>
            <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
              <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>高</Typography>
              <Typography sx={{ fontSize: 10, color: priceColor(latestBar.high, latestBar.open), fontFamily: 'monospace' }}>
                {formatPrice(latestBar.high)}
              </Typography>
            </Box>
            <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
              <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>低</Typography>
              <Typography sx={{ fontSize: 10, color: priceColor(latestBar.low, latestBar.open), fontFamily: 'monospace' }}>
                {formatPrice(latestBar.low)}
              </Typography>
            </Box>
            <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
              <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>收</Typography>
              <Typography sx={{ fontSize: 10, color: priceColor(latestBar.close, latestBar.open), fontFamily: 'monospace' }}>
                {formatPrice(latestBar.close)}
              </Typography>
            </Box>
          </Box>
          {latestBar.volume !== undefined && (
            <Box sx={{ display: 'flex', justifyContent: 'space-between', mt: 0.25 }}>
              <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>成交量</Typography>
              <Typography sx={{ fontSize: 10, color: COLORS.textSecondary, fontFamily: 'monospace' }}>
                {latestBar.volume > 1e8
                  ? `${(latestBar.volume / 1e8).toFixed(2)}亿`
                  : latestBar.volume > 1e4
                    ? `${(latestBar.volume / 1e4).toFixed(1)}万`
                    : latestBar.volume.toLocaleString()}
              </Typography>
            </Box>
          )}
        </Box>
      )}

      {/* Module navigation - takes remaining space, scrollable */}
      <Divider sx={{ my: 0.5 }} />
      <Box sx={{ flex: 1, overflow: 'auto', px: 1, pb: 1 }}>
        <Box
          sx={{
            border: `1px solid ${COLORS.accentPrimary}`,
            borderRadius: 1,
            overflow: 'hidden',
          }}
        >
          <Box sx={{ px: 2, py: 1, bgcolor: `${COLORS.accentPrimary}20`, borderBottom: `1px solid ${COLORS.accentPrimary}` }}>
            <Typography sx={{ fontSize: 12, fontWeight: 600, color: COLORS.accentPrimary }}>
              功能模块
            </Typography>
          </Box>
          <List sx={{ py: 0 }}>
            {MODULES.map((mod) => {
              const Icon = mod.icon;
              const isActive = currentPage === mod.id;
              return (
                <ListItem
                  key={mod.id}
                  onClick={() => setCurrentPage(mod.id)}
                  sx={{
                    py: 1,
                    px: 2,
                    cursor: 'pointer',
                    borderRadius: 0,
                    bgcolor: isActive ? `${COLORS.accentPrimary}20` : 'transparent',
                    borderLeft: isActive ? `3px solid ${COLORS.accentPrimary}` : '3px solid transparent',
                    '&:hover': { bgcolor: isActive ? `${COLORS.accentPrimary}25` : `${COLORS.accentPrimary}08` },
                    transition: 'all 0.15s',
                  }}
                >
                  <ListItemIcon sx={{ minWidth: 28, color: isActive ? COLORS.accentPrimary : COLORS.textSecondary }}>
                    <Icon sx={{ fontSize: 18 }} />
                  </ListItemIcon>
                  <ListItemText
                    primary={mod.label}
                    primaryTypographyProps={{
                      fontSize: 13,
                      fontWeight: isActive ? 600 : 400,
                      color: isActive ? COLORS.textPrimary : COLORS.textSecondary,
                    }}
                  />
                </ListItem>
              );
            })}
          </List>
        </Box>
      </Box>
    </Box>
  );
}
