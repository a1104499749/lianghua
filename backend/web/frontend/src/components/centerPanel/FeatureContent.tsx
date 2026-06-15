/**
 * FeatureContent - Dynamic feature panel rendered below K-line chart.
 * Switches content based on the active module selected in LeftPanel navigation.
 * All feature panels are lazy-loaded for code splitting.
 *
 * v1.1: 每个面板用 LazyBoundary 包裹，单个失败不会拖垮整个面板区域。
 */

import { Suspense } from 'react';
import Box from '@mui/material/Box';
import CircularProgress from '@mui/material/CircularProgress';
import Typography from '@mui/material/Typography';
import { COLORS } from '@/config/constants';
import { useAppStore } from '@/stores/useAppStore';
import { withLazyBoundary } from '@/components/common/LazyBoundary';

// Lazy-loaded feature panels (每个都包裹 LazyBoundary)
const IndicatorConfig = withLazyBoundary(
  () => import('@/features/indicators/IndicatorConfig'),
  'K线分析',
);
const BacktestPanel = withLazyBoundary(
  () => import('@/features/backtest/components/BacktestPanel'),
  '策略回测',
);
const FactorHub = withLazyBoundary(
  () => import('@/features/factor-hub/FactorHub'),
  '因子中心',
);
const RiskPanel = withLazyBoundary(
  () => import('@/features/risk/components/RiskPanel'),
  '风险管理',
);
const TradePanel = withLazyBoundary(
  () => import('@/features/trades/components/TradePanel'),
  '交易记录',
);
const FinancePanel = withLazyBoundary(
  () => import('@/features/finance/components/FinancePanel'),
  '财务数据',
);

/** Mapping from LeftPanel module IDs to their feature panel components. */
const PANEL_MAP: Record<string, { label: string; Component: React.ComponentType }> = {
  // 6 modules per docs/ui/03_UI详细设计与实施路线图.md §1.1
  indicators:  { label: 'K线工作台', Component: IndicatorConfig },
  'factor-hub':{ label: '因子中心',   Component: FactorHub },
  backtest:    { label: '策略实验室', Component: BacktestPanel },
  risk:        { label: '风险仪表盘', Component: RiskPanel },
  trades:      { label: '交易账本',   Component: TradePanel },
  finance:     { label: '财务看板',   Component: FinancePanel },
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
