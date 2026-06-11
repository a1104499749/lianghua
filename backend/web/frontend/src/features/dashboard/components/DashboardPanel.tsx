/**
 * DashboardPanel - Overview dashboard panel.
 * Includes quick actions, data status, watchlist, alerts, recent trades, backtest summary.
 */

import { useState, useEffect } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Divider from '@mui/material/Divider';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import Skeleton from '@mui/material/Skeleton';
import Chip from '@mui/material/Chip';
import { COLORS } from '@/config/constants';
import { useAppStore } from '@/stores/useAppStore';
import { useStockStore } from '@/stores/useStockStore';
import { useApiMutation, useApiQuery } from '@/hooks/useApi';
import { tradeService } from '@/services/tradeService';
import type { TradeRecord, TradeFilter } from '@/types/trade';
import WatchlistMonitor from './WatchlistMonitor';
import RecentAlerts from './RecentAlerts';
import BacktestSummary from './BacktestSummary';

/** --- P1-1: Quick action mutations --- */

/**
 * Fetch all data mutation.
 */
function useFetchAll() {
  return useApiMutation(
    async () => {
      const { klineService } = await import('@/services/klineService');
      return klineService.fetchAll({ skipRecentHours: 24 });
    },
  );
}

/**
 * Quick backtest all mutation.
 */
function useBacktestAll() {
  return useApiMutation(
    async () => {
      const { default: apiClient } = await import('@/services/apiClient');
      return apiClient.post<{ message: string }>('/api/backtest_all');
    },
  );
}

/** --- P1-5: recent trades hook --- */
function useRecentTrades() {
  return useApiQuery(
    ['dashboard', 'recent-trades'],
    () => tradeService.getTrades({ page: 1, pageSize: 5 }),
    { staleTime: 30_000 },
  );
}

export default function DashboardPanel() {
  const currentStock = useStockStore((s) => s.currentStock);
  const addToast = useAppStore((s) => s.addToast);

  const fetchAllMutation = useFetchAll();
  const backtestAllMutation = useBacktestAll();
  const { data: recentTrades, isLoading: tradesLoading } = useRecentTrades();

  // Derive last update time / WS status / K-line types (static mock for now)
  const [mockLastUpdate] = useState<string>(() => {
    const d = new Date();
    return `${d.getHours().toString().padStart(2, '0')}:${d.getMinutes().toString().padStart(2, '0')}:${d.getSeconds().toString().padStart(2, '0')}`;
  });

  const handleFetchAll = () => {
    fetchAllMutation.mutate(undefined as void, {
      onSuccess: (data) => addToast(data.message || '数据获取成功', 'success'),
      onError: (err: Error) => addToast(`获取失败: ${err.message}`, 'error'),
    });
  };

  const handleBacktestAll = () => {
    backtestAllMutation.mutate(undefined as void, {
      onSuccess: (data) => addToast(data.message || '回测完成', 'success'),
      onError: (err: Error) => addToast(`回测失败: ${err.message}`, 'error'),
    });
  };

  const handleFeatureToast = (name: string) => {
    addToast(`${name}功能开发中`, 'info');
  };

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
        仪表盘
      </Typography>

      {/* ---- P1-1: Quick Action Buttons ---- */}
      <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
        <Button
          variant="outlined"
          size="small"
          onClick={handleFetchAll}
          disabled={fetchAllMutation.isPending}
          startIcon={fetchAllMutation.isPending ? <CircularProgress size={14} /> : <QuickIcon>🔄</QuickIcon>}
          sx={{ fontSize: 11, textTransform: 'none', py: 0.5 }}
        >
          {fetchAllMutation.isPending ? '获取中...' : '获取数据'}
        </Button>
        <Button
          variant="outlined"
          size="small"
          onClick={handleBacktestAll}
          disabled={backtestAllMutation.isPending}
          startIcon={backtestAllMutation.isPending ? <CircularProgress size={14} /> : <QuickIcon>▶</QuickIcon>}
          sx={{ fontSize: 11, textTransform: 'none', py: 0.5 }}
        >
          {backtestAllMutation.isPending ? '回测中...' : '快速回测'}
        </Button>
        <Button
          variant="outlined"
          size="small"
          onClick={() => handleFeatureToast('异常检测')}
          startIcon={<QuickIcon>🔍</QuickIcon>}
          sx={{ fontSize: 11, textTransform: 'none', py: 0.5 }}
        >
          异常检测
        </Button>
        <Button
          variant="outlined"
          size="small"
          onClick={() => handleFeatureToast('行业分析')}
          startIcon={<QuickIcon>🏭</QuickIcon>}
          sx={{ fontSize: 11, textTransform: 'none', py: 0.5 }}
        >
          行业分析
        </Button>
      </Box>

      {/* ---- P1-3: Data Status Card ---- */}
      <Box
        sx={{
          p: 1.5,
          borderRadius: 1,
          bgcolor: COLORS.bgCard,
          border: `1px solid ${COLORS.borderColor}`,
          display: 'flex',
          flexDirection: 'column',
          gap: 1,
        }}
      >
        <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 11, fontWeight: 600 }}>
          数据状态
        </Typography>
        <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
          <Box>
            <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, display: 'block' }}>
              最后更新
            </Typography>
            <Typography sx={{ fontSize: 12, color: COLORS.textPrimary, fontFamily: 'monospace' }}>
              {mockLastUpdate}
            </Typography>
          </Box>
          <Box>
            <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, display: 'block' }}>
              WS 状态
            </Typography>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
              <Box
                sx={{
                  width: 7,
                  height: 7,
                  borderRadius: '50%',
                  bgcolor: COLORS.colorDown,
                  animation: 'pulse 2s infinite',
                  '@keyframes pulse': { '0%,100%': { opacity: 1 }, '50%': { opacity: 0.4 } },
                }}
              />
              <Typography sx={{ fontSize: 11, color: COLORS.colorDown }}>已连接</Typography>
            </Box>
          </Box>
        </Box>
        <Box>
          <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, display: 'block', mb: 0.5 }}>
            K线类型
          </Typography>
          <Box sx={{ display: 'flex', gap: 0.5 }}>
            {['日线', '周线', '月线'].map((label) => (
              <Chip
                key={label}
                label={label}
                size="small"
                sx={{
                  height: 18,
                  fontSize: 9,
                  bgcolor: COLORS.bgSecondary,
                  color: COLORS.textSecondary,
                }}
              />
            ))}
          </Box>
        </Box>
      </Box>

      {/* Current Stock */}
      {currentStock && (
        <Box
          sx={{
            p: 1.5,
            borderRadius: 1,
            bgcolor: COLORS.bgCard,
            border: `1px solid ${COLORS.borderColor}`,
            display: 'flex',
            alignItems: 'center',
            gap: 1,
          }}
        >
          <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
            当前股票
          </Typography>
          <Typography variant="body2" sx={{ fontWeight: 600, fontSize: 13 }}>
            {currentStock}
          </Typography>
        </Box>
      )}

      {/* Watchlist */}
      <Divider />
      <Box>
        <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12, mb: 1 }}>
          自选股监控
        </Typography>
        <WatchlistMonitor />
      </Box>

      {/* Recent Alerts */}
      <Divider />
      <Box>
        <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12, mb: 1 }}>
          最近预警
        </Typography>
        <RecentAlerts />
      </Box>

      {/* ---- P1-5: Recent Trades ---- */}
      <Divider />
      <Box>
        <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12, mb: 1 }}>
          最近交易
        </Typography>

        {tradesLoading ? (
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
            {[1, 2, 3].map((i) => (
              <Skeleton key={i} variant="rectangular" height={36} sx={{ borderRadius: 1, bgcolor: COLORS.bgCard }} />
            ))}
          </Box>
        ) : recentTrades?.trades && recentTrades.trades.length > 0 ? (
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
            {recentTrades.trades.slice(0, 5).map((trade: TradeRecord) => {
              const isBuy = trade.direction === 'buy';
              return (
                <Box
                  key={trade.id}
                  sx={{
                    display: 'flex',
                    alignItems: 'center',
                    py: 0.5,
                    px: 1,
                    borderRadius: 1,
                    bgcolor: COLORS.bgCard,
                    justifyContent: 'space-between',
                  }}
                >
                  <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                    <Typography sx={{ fontSize: 11, fontFamily: 'monospace', color: COLORS.textPrimary }}>
                      {(trade.code ?? '').replace(/^(SH|SZ|HK|US)\./, '')}
                    </Typography>
                    <Chip
                      label={isBuy ? '买' : '卖'}
                      size="small"
                      sx={{
                        height: 16,
                        fontSize: 9,
                        fontWeight: 600,
                        bgcolor: isBuy ? `${COLORS.colorUp}22` : `${COLORS.colorDown}22`,
                        color: isBuy ? COLORS.colorUp : COLORS.colorDown,
                      }}
                    />
                  </Box>
                  <Box sx={{ textAlign: 'right' }}>
                    <Typography sx={{ fontSize: 11, color: COLORS.textPrimary, fontFamily: 'monospace' }}>
                      {trade.price != null ? Number(trade.price).toFixed(2) : '-'}
                    </Typography>
                    <Typography sx={{ fontSize: 9, color: COLORS.textMuted }}>
                      {trade.settle_date ?? '-'}
                    </Typography>
                  </Box>
                </Box>
              );
            })}
          </Box>
        ) : (
          <Typography variant="body2" sx={{ color: COLORS.textMuted, fontSize: 12, textAlign: 'center', py: 1 }}>
            暂无交易记录
          </Typography>
        )}
      </Box>

      {/* Backtest Summary */}
      <Divider />
      <Box>
        <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12, mb: 1 }}>
          回测历史
        </Typography>
        <BacktestSummary />
      </Box>
    </Box>
  );
}

/** Small icon wrapper for quick-action buttons */
function QuickIcon({ children }: { children: React.ReactNode }) {
  return (
    <Box component="span" sx={{ fontSize: 14, lineHeight: 1 }}>
      {children}
    </Box>
  );
}
