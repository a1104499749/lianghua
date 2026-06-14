/**
 * FeatureContent - Dynamic feature panel rendered below K-line chart.
 * Switches content based on the active module selected in LeftPanel navigation.
 * All feature panels are lazy-loaded for code splitting.
 */

import { Suspense, lazy } from 'react';
import Box from '@mui/material/Box';
import CircularProgress from '@mui/material/CircularProgress';
import Typography from '@mui/material/Typography';
import { COLORS } from '@/config/constants';
import { useAppStore } from '@/stores/useAppStore';

// Lazy-loaded feature panels
const IndicatorConfig = lazy(() => import('@/features/indicators/IndicatorConfig'));
const BacktestPanel = lazy(() => import('@/features/backtest/components/BacktestPanel'));
const AlertPanel = lazy(() => import('@/features/alert/components/AlertPanel'));
const FactorStatsPanel = lazy(() => import('@/features/stats/components/FactorStatsPanel'));
const RiskPanel = lazy(() => import('@/features/risk/components/RiskPanel'));
const FactorPanel = lazy(() => import('@/features/factor/components/FactorPanel'));
const TradePanel = lazy(() => import('@/features/trades/components/TradePanel'));
const FinancePanel = lazy(() => import('@/features/finance/components/FinancePanel'));
const EvaluationPanel = lazy(() => import('@/features/event/components/EvaluationPanel'));

/** Mapping from LeftPanel module IDs to their feature panel components. */
const PANEL_MAP: Record<string, { label: string; Component: React.LazyExoticComponent<React.ComponentType> }> = {
  indicators: { label: 'K线分析', Component: IndicatorConfig },
  backtest: { label: '策略回测', Component: BacktestPanel },
  alerts: { label: '预警系统', Component: AlertPanel },
  // ✅ v1.1: 统计分析面板重写为 FactorStatsPanel，数据源改为 factor_value / event_evaluation
  // 原 StatsPanel（基于 stats_algorithms.py 的旧实现）已废弃，但保留文件以便回退
  stats: { label: '因子统计', Component: FactorStatsPanel },
  risk: { label: '风险管理', Component: RiskPanel },
  factor: { label: '因子分析', Component: FactorPanel },
  evaluation: { label: '信号评测', Component: EvaluationPanel },
  trades: { label: '交易记录', Component: TradePanel },
  finance: { label: '财务数据', Component: FinancePanel },
};

function LoadingFallback() {
  return (
    <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: 200 }}>
      <CircularProgress size={24} />
    </Box>
  );
}

export default function FeatureContent() {
  const currentPage = useAppStore((s) => s.currentPage);
  const entry = PANEL_MAP[currentPage];

  // When no specific module is selected (or current page doesn't map to a panel)
  if (!entry) {
    return (
      <Box
        sx={{
          flex: 1,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          bgcolor: 'background.default',
        }}
      >
        <Typography sx={{ fontSize: 13, color: COLORS.textMuted }}>
          请从左侧选择功能模块
        </Typography>
      </Box>
    );
  }

  const { Component } = entry;

  return (
    <Box
      sx={{
        flex: 1,
        overflow: 'auto',
        bgcolor: 'background.default',
        borderTop: `1px solid ${COLORS.borderColor}`,
        p: 1.5,
      }}
    >
      <Suspense fallback={<LoadingFallback />}>
        <Component />
      </Suspense>
    </Box>
  );
}
