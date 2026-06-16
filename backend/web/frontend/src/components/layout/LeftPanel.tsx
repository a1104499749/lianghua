/**
 * LeftPanel - Stock list + holdings + search + OHLCV snapshot + 6-module navigation.
 * Width: 240px.
 *
 * Structure:
 *   - Tab navigation: 自选股 / 持仓 / custom portfolios
 *   - StockList or HoldingsList based on active tab (collapsible)
 *   - OHLCV snapshot for active stock
 *   - 6 functional module navigation items (K线工作台 / 因子中心 / 策略实验室 /
 *     风险仪表盘 / 交易账本 / 财务看板)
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
import SettingsIcon from '@mui/icons-material/Settings';
import Tooltip from '@mui/material/Tooltip';
import { useQuery } from '@tanstack/react-query';
import { LAYOUT, COLORS } from '@/config/constants';
import StockList from '@/features/stockList/StockList';
import HoldingsList from '@/features/holdings/HoldingsList';
import { useStockStore } from '@/stores/useStockStore';
import { useAppStore } from '@/stores/useAppStore';
import { apiKlineApiKlineCodeGet } from '@/api/generated';
import { useApiStocksApiStocksGet } from '@/api/generated';
import { transformStocks } from '@/lib/transforms/stock';
import type { StockInfo } from '@/types/stock';
import type { KLineDataPoint } from '@/types/kline';
import {
  TrendingUp,
  Science,
  Biotech,
  Shield,
  AccountBalanceWallet,
  Assessment,
} from '@mui/icons-material';

/** Tab definition for the top navigation */
interface PortfolioTab {
  id: string;
  label: string;
}

/** Built-in tabs + extensible custom portfolios */
const BUILT_IN_TABS: PortfolioTab[] = [
  { id: 'watchlist', label: '自选股' },
  { id: 'holdings', label: '持仓' },
];

/**
 * 6 functional module navigation items per docs/ui/03_UI详细设计与实施路线图.md §1.1.
 * Replaces the previous 9-module layout (split: stats / factor / evaluation / alerts
 * were consolidated into the 因子中心 hub).
 */
const MODULES = [
  { id: 'indicators',  label: 'K线工作台',  icon: TrendingUp },
  { id: 'factor-hub',  label: '因子中心',    icon: Biotech },
  { id: 'backtest',    label: '策略实验室',  icon: Science },
  { id: 'risk',        label: '风险仪表盘',  icon: Shield },
  { id: 'trades',      label: '交易账本',    icon: AccountBalanceWallet },
  { id: 'finance',     label: '财务看板',    icon: Assessment },
] as const;

export default function LeftPanel() {
  const currentStock = useStockStore((s) => s.currentStock);
  const setCurrentStock = useStockStore((s) => s.setCurrentStock);
  const currentPeriod = useStockStore((s) => s.currentPeriod);
  const currentPage = useAppStore((s) => s.currentPage);
  const setCurrentPage = useAppStore((s) => s.setCurrentPage);
  const [stockListExpanded, setStockListExpanded] = useState(true);

  // Active portfolio tab (defaults to watchlist)
  const [activeTab, setActiveTab] = useState<string>('watchlist');

  const toggleStockList = useCallback(() => {
    setStockListExpanded((v) => !v);
  }, []);

  // Fetch stock list for auto-select (orval hook + transform select)
  const { data: apiStocks = [] } = useApiStocksApiStocksGet({
    query: {
      staleTime: 300_000,
      select: (resp) => transformStocks(resp),
    },
  });

  // Auto-select first stock when none is selected
  useEffect(() => {
    if (!currentStock && apiStocks.length > 0) {
      setCurrentStock(apiStocks[0].code);
    }
  }, [currentStock, apiStocks, setCurrentStock]);

  // Fetch OHLCV data for the active stock (函数式调 orval 生成的 GET 端点)
  const { data: klineData } = useQuery<KLineDataPoint[]>({
    queryKey: ['kline-ohlcv', currentStock, currentPeriod],
    queryFn: async () => {
      if (!currentStock) return [];
      const resp = await apiKlineApiKlineCodeGet(currentStock, { type: currentPeriod });
      return (resp as unknown as { data?: KLineDataPoint[] })?.data ?? [];
    },
    enabled: !!currentStock,
    staleTime: 30_000,
  });

  const latestBar = Array.isArray(klineData) && klineData.length > 0 ? klineData[klineData.length - 1] : null;

  const handleStockChange = (stock: StockInfo) => {
    setCurrentStock(stock.code);
  };

  /** When user clicks a holding stock, switch to watchlist tab and select that stock */
  const handleHoldingStockSelect = useCallback((code: string) => {
    setCurrentStock(code);
  }, [setCurrentStock]);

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

  // Get active tab label
  const activeTabLabel = BUILT_IN_TABS.find((t) => t.id === activeTab)?.label ?? '自选股';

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
        overflow: 'auto',
        flexShrink: 0,
      }}
    >
      {/* Portfolio tab navigation */}
      <Box
        sx={{
          display: 'flex',
          alignItems: 'center',
          borderBottom: `1px solid ${COLORS.borderColor}`,
          bgcolor: COLORS.bgSecondary,
          px: 0.5,
          flexShrink: 0,
        }}
      >
        {BUILT_IN_TABS.map((tab) => (
          <Box
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            sx={{
              flex: 1,
              textAlign: 'center',
              py: 0.75,
              cursor: 'pointer',
              fontSize: 12,
              fontWeight: activeTab === tab.id ? 600 : 400,
              color: activeTab === tab.id ? COLORS.accentPrimary : COLORS.textSecondary,
              borderBottom: activeTab === tab.id ? `2px solid ${COLORS.accentPrimary}` : '2px solid transparent',
              transition: 'all 0.15s',
              '&:hover': {
                color: COLORS.textPrimary,
                bgcolor: `${COLORS.accentPrimary}08`,
              },
            }}
          >
            {tab.label}
          </Box>
        ))}
        {/* Settings button for portfolio management */}
        <Tooltip title="管理投资组合" placement="right">
          <IconButton
            size="small"
            sx={{
              color: COLORS.textMuted,
              p: 0.5,
              ml: 0.25,
              '&:hover': { color: COLORS.accentPrimary },
            }}
          >
            <SettingsIcon sx={{ fontSize: 16 }} />
          </IconButton>
        </Tooltip>
      </Box>

      {/* Stock list / Holdings section - collapsible */}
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
            {activeTabLabel}
          </Typography>
          <IconButton size="small" sx={{ color: COLORS.textMuted, p: 0 }}>
            {stockListExpanded ? (
              <ExpandLessIcon sx={{ fontSize: 16 }} />
            ) : (
              <ExpandMoreIcon sx={{ fontSize: 16 }} />
            )}
          </IconButton>
        </Box>

        {/* Content: StockList or HoldingsList based on active tab */}
        {stockListExpanded && (
          <Box
            sx={{
              maxHeight: 'calc(28px * 20 + 40px)',
              overflow: 'auto',
              display: 'flex',
              flexDirection: 'column',
            }}
          >
            {activeTab === 'watchlist' ? (
              <StockList currentStock={activeStock} onStockChange={handleStockChange} />
            ) : activeTab === 'holdings' ? (
              <HoldingsList
                currentStock={currentStock}
                onStockSelect={handleHoldingStockSelect}
              />
            ) : null}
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
