/**
 * BacktestPanel - Strategy backtesting configuration and results.
 * P1-2: Added strategy card list below the Select for visual selection.
 */

import { useState, useEffect } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import Divider from '@mui/material/Divider';
import Chip from '@mui/material/Chip';
import Skeleton from '@mui/material/Skeleton';
import { COLORS } from '@/config/constants';
import { useStockStore } from '@/stores/useStockStore';
import { useRunBacktest, useBacktestResults } from '../hooks/useBacktest';
import strategyService from '@/services/strategyService';
import BacktestConfig from './BacktestConfig';
import EquityCurve from './EquityCurve';
import TradeHistory from './TradeHistory';
import type { BacktestParams, BacktestResult } from '@/types/backtest';
import type { StrategyInfo } from '@/types/strategy';

/** Strategy category color map */
const CATEGORY_COLORS: Record<StrategyInfo['category'], string> = {
  trend: '#3b82f6',
  mean_reversion: '#8b5cf6',
  momentum: '#f97316',
  arbitrage: '#06b6d4',
  ml: '#ec4899',
  custom: '#14b8a6',
};

const CATEGORY_LABELS: Record<StrategyInfo['category'], string> = {
  trend: '趋势跟踪',
  mean_reversion: '均值回归',
  momentum: '动量策略',
  arbitrage: '套利策略',
  ml: '机器学习',
  custom: '自定义',
};

const DEFAULT_PARAMS: BacktestParams = {
  strategy: 'ma_cross',
  fast_period: 5,
  slow_period: 20,
  initial_capital: 100000,
};

export default function BacktestPanel() {
  const currentStock = useStockStore((s) => s.currentStock);
  const [params, setParams] = useState<BacktestParams>(DEFAULT_PARAMS);
  const [result, setResult] = useState<BacktestResult | null>(null);
  const [strategies, setStrategies] = useState<StrategyInfo[]>([]);
  const [strategiesLoading, setStrategiesLoading] = useState(true);

  const runBacktest = useRunBacktest();
  const { data: history } = useBacktestResults();

  // P1-2: Load strategies for card list
  useEffect(() => {
    let cancelled = false;
    setStrategiesLoading(true);
    strategyService.fetchStrategies()
      .then((data) => { if (!cancelled) setStrategies(data); })
      .catch(() => { /* silently ignore */ })
      .finally(() => { if (!cancelled) setStrategiesLoading(false); });
    return () => { cancelled = true; };
  }, []);

  const handleRun = () => {
    if (!currentStock) return;
    runBacktest.mutate(
      { code: currentStock, params },
      {
        onSuccess: (data) => {
          setResult(data);
        },
      }
    );
  };

  const handleStrategyCardClick = (strategy: StrategyInfo) => {
    setParams((prev) => ({ ...prev, strategy: strategy.id as BacktestParams['strategy'] }));
  };

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
        策略回测
      </Typography>

      {/* Config */}
      <BacktestConfig params={params} onChange={setParams} />

      {/* P1-2: Strategy card list */}
      <Divider />
      <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 11 }}>
        策略库
      </Typography>

      {strategiesLoading ? (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
          {[1, 2, 3].map((i) => (
            <Skeleton key={i} variant="rectangular" height={52} sx={{ borderRadius: 1 }} />
          ))}
        </Box>
      ) : strategies.length === 0 ? (
        <Typography variant="body2" sx={{ color: COLORS.textMuted, fontSize: 11, textAlign: 'center', py: 1 }}>
          暂无策略可用
        </Typography>
      ) : (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5, maxHeight: 200, overflowY: 'auto' }}>
          {strategies.map((s) => {
            const isSelected = params.strategy === s.id;
            const catColor = CATEGORY_COLORS[s.category] || '#888';
            return (
              <Box
                key={s.id}
                onClick={() => handleStrategyCardClick(s)}
                sx={{
                  p: 1,
                  borderRadius: 1,
                  cursor: 'pointer',
                  bgcolor: isSelected ? `${COLORS.accentPrimary}14` : COLORS.bgCard,
                  border: `1px solid ${isSelected ? COLORS.accentPrimary : COLORS.borderColor}`,
                  transition: 'all 0.15s',
                  '&:hover': { borderColor: COLORS.accentPrimary },
                }}
              >
                <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 0.5 }}>
                  <Typography sx={{ fontSize: 12, fontWeight: 600, color: COLORS.textPrimary }}>
                    {s.name}
                  </Typography>
                  <Chip
                    label={CATEGORY_LABELS[s.category] || s.category}
                    size="small"
                    sx={{
                      height: 16,
                      fontSize: 8,
                      bgcolor: `${catColor}22`,
                      color: catColor,
                      flexShrink: 0,
                    }}
                  />
                </Box>
                <Typography
                  sx={{
                    fontSize: 10,
                    color: COLORS.textMuted,
                    mt: 0.25,
                    lineHeight: 1.3,
                    display: '-webkit-box',
                    WebkitLineClamp: 2,
                    WebkitBoxOrient: 'vertical',
                    overflow: 'hidden',
                  }}
                >
                  {s.description}
                </Typography>
              </Box>
            );
          })}
        </Box>
      )}

      {/* Run Button */}
      <Button
        variant="contained"
        size="small"
        onClick={handleRun}
        disabled={runBacktest.isPending || !currentStock}
        startIcon={runBacktest.isPending ? <CircularProgress size={16} /> : null}
      >
        {runBacktest.isPending ? '回测中...' : '运行回测'}
      </Button>

      {runBacktest.isError && (
        <Typography variant="body2" sx={{ color: COLORS.colorUp, fontSize: 12 }}>
          回测失败: {(runBacktest.error as Error)?.message || '未知错误'}
        </Typography>
      )}

      {/* Results */}
      {result && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            回测结果
          </Typography>

          {/* Metrics */}
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <MetricCard label="总收益率" value={`${((result.total_return ?? 0) * 100).toFixed(2)}%`} positive={(result.total_return ?? 0) >= 0} />
            <MetricCard label="胜率" value={`${((result.win_rate ?? 0) * 100).toFixed(1)}%`} />
            <MetricCard label="最大回撤" value={`${((result.max_drawdown ?? 0) * 100).toFixed(2)}%`} positive={false} />
            <MetricCard label="夏普比率" value={result.sharpe_ratio?.toFixed(2) ?? '-'} />
            <MetricCard label="总交易数" value={String(result.total_trades ?? 0)} />
            <MetricCard label="盈亏比" value={result.profit_factor?.toFixed(2) ?? '-'} />
          </Box>

          {/* Equity Curve */}
          <EquityCurve data={result.equity_curve} />

          {/* Trade History */}
          <TradeHistory trades={result.trades} />
        </>
      )}

      {/* History */}
      {history && history.length > 0 && !result && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            历史回测记录
          </Typography>
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
            {history.slice(0, 10).map((h, i) => (
              <Box
                key={i}
                sx={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  py: 0.5,
                  px: 1,
                  borderRadius: 1,
                  bgcolor: COLORS.bgCard,
                }}
              >
                <Box>
                  <Typography variant="body2" sx={{ fontSize: 12 }}>
                    {h.code} - {h.strategy}
                  </Typography>
                  <Typography variant="caption" sx={{ color: COLORS.textMuted }}>
                    {h.run_date}
                  </Typography>
                </Box>
                <Chip
                  label={`${(h.total_return * 100).toFixed(1)}%`}
                  size="small"
                  sx={{
                    height: 20,
                    fontSize: 10,
                    bgcolor: h.total_return >= 0 ? `${COLORS.colorUp}22` : `${COLORS.colorDown}22`,
                    color: h.total_return >= 0 ? COLORS.colorUp : COLORS.colorDown,
                  }}
                />
              </Box>
            ))}
          </Box>
        </>
      )}
    </Box>
  );
}

function MetricCard({ label, value, positive }: { label: string; value: string; positive?: boolean }) {
  return (
    <Box
      sx={{
        p: 1,
        borderRadius: 1,
        bgcolor: COLORS.bgCard,
        display: 'flex',
        flexDirection: 'column',
        gap: 0.25,
      }}
    >
      <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
        {label}
      </Typography>
      <Typography
        variant="body2"
        sx={{
          fontWeight: 600,
          fontSize: 13,
          color: positive === true ? COLORS.colorUp : positive === false ? COLORS.colorDown : COLORS.textPrimary,
        }}
      >
        {value}
      </Typography>
    </Box>
  );
}
