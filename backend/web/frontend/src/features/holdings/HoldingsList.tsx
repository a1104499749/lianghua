/**
 * HoldingsList - Displays portfolio holdings with real-time snapshots.
 *
 * Features:
 * - Loads holdings from /api/trades/holdings via useHoldings hook
 * - Uses useMarketSnapshot hook for real-time price data
 * - 3-column layout: left (stock info), middle (cost + PnL), right (price + change%)
 * - Settings button for portfolio management
 *
 * Each holding card shows: name, code, quantity, avg_cost, PnL, current price, change%
 */

import { useState, useCallback } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import IconButton from '@mui/material/IconButton';
import RefreshIcon from '@mui/icons-material/Refresh';
import LinearProgress from '@mui/material/LinearProgress';
import { useQueryClient } from '@tanstack/react-query';
import { COLORS } from '@/config/constants';
import { useWebSocket } from '@/hooks/useWebSocket';
import { fetchAllStocksApiFetchAllPost } from '@/api/generated';
import { useHoldings } from '@/features/trades/hooks/useTrades';
import { useMarketSnapshot } from '@/hooks/useMarketSnapshot';
import type { HoldingRecord, Snapshot } from '@/types/trade';

interface HoldingsListProps {
  /** Called when user clicks a holding stock to view its chart */
  onStockSelect?: (code: string) => void;
  /** Currently active stock code */
  currentStock?: string;
}

/** Individual holding card with 3-column layout */
const HoldingCard: React.FC<{
  holding: HoldingRecord;
  isActive: boolean;
  snapshot?: Snapshot;
  onClick: () => void;
}> = ({ holding, isActive, snapshot, onClick }) => {
  // Use snapshot data for right column (price + change%), fallback to holding data
  const displayPrice = snapshot?.price ?? holding.current_price;
  const displayChangePct = snapshot?.changePercent ?? 0;
  const displayChangeAmount = snapshot?.change ?? 0;

  // PnL data for middle column
  const pnlAmount = holding.unrealized_pnl;
  const pnlPct = holding.unrealized_pnl_pct;
  const isPositivePnl = pnlAmount >= 0;
  const pnlColor = isPositivePnl ? COLORS.colorUp : COLORS.colorDown;

  return (
    <Box
      onClick={onClick}
      sx={{
        display: 'flex',
        alignItems: 'center',
        px: 2,
        py: 1.5,
        cursor: 'pointer',
        transition: 'all 0.15s ease',
        borderLeft: `3px solid ${isActive ? COLORS.accentPrimary : 'transparent'}`,
        bgcolor: isActive ? 'rgba(59, 130, 246, 0.1)' : 'transparent',
        '&:hover': {
          bgcolor: isActive ? 'rgba(59, 130, 246, 0.15)' : '#292e36',
        },
        minWidth: 280,
      }}
    >
      {/* Left Column (40%): Stock info */}
      <Box sx={{ flex: '0 0 35%', minWidth: 0, mr: 1 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, mb: 0.5 }}>
          <Typography
            sx={{
              fontSize: 13,
              fontWeight: 500,
              color: isActive ? COLORS.accentPrimary : COLORS.textPrimary,
              overflow: 'hidden',
              textOverflow: 'ellipsis',
              whiteSpace: 'nowrap',
            }}
          >
            {holding.name}
          </Typography>
        </Box>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, mb: 0.5 }}>
          <Typography sx={{ fontSize: 10, color: COLORS.textMuted, fontFamily: 'monospace' }}>
            {holding.code}
          </Typography>
        </Box>
        {/* Quantity */}
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
          <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
            {holding.quantity}股
          </Typography>
        </Box>
      </Box>

      {/* Middle Column (30%): Cost + PnL */}
      <Box sx={{ flex: '0 0 35%', mr: 1 }}>
        <Typography sx={{ fontSize: 10, color: COLORS.textMuted, mb: 0.25 }}>
          成本: {holding.avg_cost.toFixed(2)}
        </Typography>
        <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 0.5 }}>
          <Typography sx={{ fontSize: 11, color: pnlColor, fontWeight: 600, fontFamily: 'monospace' }}>
            {isPositivePnl ? '+' : ''}{pnlAmount.toFixed(0)}
          </Typography>
          <Typography sx={{ fontSize: 10, color: pnlColor, fontFamily: 'monospace' }}>
            ({isPositivePnl ? '+' : ''}{pnlPct.toFixed(2)}%)
          </Typography>
        </Box>
      </Box>

      {/* Right Column (30%): Price + Change% */}
      <Box sx={{ textAlign: 'right', flex: '0 0 30%' }}>
        <Typography
          sx={{
            fontSize: 14,
            fontWeight: 600,
            color: displayPrice > 0 ? COLORS.textPrimary : COLORS.textMuted,
            fontFamily: 'monospace',
            lineHeight: 1.3,
          }}
        >
          {displayPrice > 0 ? displayPrice.toFixed(2) : '--'}
        </Typography>
        <Typography
          sx={{
            fontSize: 11,
            fontWeight: 500,
            color: displayChangePct > 0 ? COLORS.colorUp : displayChangePct < 0 ? COLORS.colorDown : COLORS.textMuted,
            fontFamily: 'monospace',
            lineHeight: 1.2,
          }}
        >
          {displayChangePct > 0 ? '+' : ''}{displayChangePct.toFixed(2)}%
        </Typography>
      </Box>
    </Box>
  );
};

const HoldingsList: React.FC<HoldingsListProps> = ({ onStockSelect, currentStock }) => {
  const { data: holdings = [], isLoading, refetch } = useHoldings();
  const queryClient = useQueryClient();
  const { subscribeByTaskId } = useWebSocket();
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [refreshMsg, setRefreshMsg] = useState('');

  // Use useMarketSnapshot hook for real-time data
  const codes = holdings.map(h => h.code).filter(Boolean);
  const { snapshot: priceMap, isLoading: snapshotLoading } = useMarketSnapshot(codes);

  /** One-click refresh: snapshot prices + incremental K-line data */
  const handleRefresh = useCallback(async () => {
    if (isRefreshing) return;
    setIsRefreshing(true);
    setRefreshMsg('刷新持仓行情...');

    try {
      // Step 1: Refetch holdings from DB
      refetch();

      // Step 2: Fetch real-time prices (useMarketSnapshot will auto-refresh)
      // No need to manually fetch - useMarketSnapshot handles it

      // Step 3: Incremental K-line data for held stocks
      setRefreshMsg('刷新K线数据...');
      const codes = holdings.map((h) => h.code).filter(Boolean);
      if (codes.length > 0) {
        const unsub = subscribeByTaskId('data_fetch', (data) => {
          const progress = data as { status?: string; detail?: string };
          if (progress.detail) setRefreshMsg(progress.detail);
          if (progress.status === 'done' || progress.status === 'error' || progress.status === 'cancelled') {
            queryClient.invalidateQueries({ queryKey: ['kline'] });
            setIsRefreshing(false);
            setRefreshMsg('');
            unsub();
          }
        });

        // 或val 函数式调用 (POST /api/fetch_all)
        await fetchAllStocksApiFetchAllPost({
          klineTypes: ['K_DAY', 'K_WEEK', 'K_MON', 'K_QUARTER', 'K_YEAR'],
          kline_types: ['K_DAY', 'K_WEEK', 'K_MON', 'K_QUARTER', 'K_YEAR'],
          skipRecentHours: 4,
          skip_recent_hours: 4,
        });
      } else {
        setIsRefreshing(false);
        setRefreshMsg('');
      }
    } catch (err) {
      console.error('[HoldingsList] Refresh error:', err);
      queryClient.invalidateQueries({ queryKey: ['kline'] });
      setIsRefreshing(false);
      setRefreshMsg('');
    }
  }, [isRefreshing, refetch, holdings, subscribeByTaskId, queryClient]);

  // Summary stats
  const totalValue = holdings.reduce((sum, h) => sum + h.market_value, 0);
  const totalPnl = holdings.reduce((sum, h) => sum + h.unrealized_pnl, 0);
  const totalPnlPct = totalValue > 0 ? (totalPnl / (totalValue - totalPnl)) * 100 : 0;
  const isPnlPositive = totalPnl >= 0;

  return (
    <Box sx={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
      {/* Summary header */}
      {holdings.length > 0 && (
        <Box
          sx={{
            px: 2,
            py: 1,
            borderBottom: `1px solid ${COLORS.borderColor}`,
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}
        >
          <Box>
            <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
              总市值
            </Typography>
            <Typography
              sx={{
                fontSize: 13,
                fontWeight: 600,
                color: COLORS.textPrimary,
                fontFamily: 'monospace',
              }}
            >
              {totalValue > 1e8
                ? `${(totalValue / 1e8).toFixed(2)}亿`
                : totalValue > 1e4
                  ? `${(totalValue / 1e4).toFixed(1)}万`
                  : totalValue.toLocaleString()}
            </Typography>
          </Box>
          <Box sx={{ textAlign: 'right' }}>
            <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
              总盈亏
            </Typography>
            <Typography
              sx={{
                fontSize: 13,
                fontWeight: 600,
                color: isPnlPositive ? COLORS.colorUp : COLORS.colorDown,
                fontFamily: 'monospace',
              }}
            >
              {isPnlPositive ? '+' : ''}{totalPnlPct.toFixed(2)}%
            </Typography>
          </Box>
        </Box>
      )}

      {/* Holdings list */}
      <Box sx={{ flex: 1, overflowY: 'auto', py: 1 }}>
        {isLoading && holdings.length === 0 ? (
          <Box sx={{ p: 2, textAlign: 'center', color: COLORS.textMuted, fontSize: 13 }}>
            加载持仓数据中...
          </Box>
        ) : holdings.length === 0 ? (
          <Box sx={{ p: 2, textAlign: 'center', color: COLORS.textMuted, fontSize: 13 }}>
            暂无持仓记录
          </Box>
        ) : (
          holdings.map((holding) => (
            <HoldingCard
              key={holding.code}
              holding={holding}
              isActive={currentStock === holding.code}
              snapshot={priceMap[holding.code]}
              onClick={() => onStockSelect?.(holding.code)}
            />
          ))
        )}
      </Box>

      {/* Footer: refresh button */}
      <Box sx={{ px: 2, py: 1.5 }}>
        <IconButton
          size="small"
          onClick={handleRefresh}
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
            {isRefreshing ? (refreshMsg || '刷新中...') : '刷新持仓'}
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
    </Box>
  );
};

export default HoldingsList;
