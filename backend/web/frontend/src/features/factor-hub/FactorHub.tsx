/**
 * FactorHub - 因子中心 (Module ②).
 *
 * Replaces the legacy 4 separate entries (alerts / stats / factor / evaluation)
 * with a single 3-tab hub. Per docs/ui/03_UI详细设计与实施路线图.md §四:
 *
 *   Tab1 因子概览    → FactorPanel (因子列表 + IC + 分层 + 衰减 + 选股)
 *   Tab2 信号订阅    → SignalSubscriptionPanel
 *   Tab3 评测报告    → FactorStatsPanel + EvaluationPanel
 *
 * The child panels remain unchanged — this shell is purely a router/tabs
 * container, so all existing business logic, hooks, and tests stay intact.
 */

import { useState } from 'react';
import Box from '@mui/material/Box';
import Tab from '@mui/material/Tab';
import Tabs from '@mui/material/Tabs';
import Typography from '@mui/material/Typography';
import { COLORS } from '@/config/constants';
import { withLazyBoundary } from '@/components/common/LazyBoundary';

const FactorOverviewTab = withLazyBoundary(
  () => import('@/features/factor/components/FactorPanel'),
  '因子概览',
);
const SignalSubscribeTab = withLazyBoundary(
  () => import('@/features/event/components/SignalSubscriptionPanel'),
  '信号订阅',
);
const EvaluationReportTab = withLazyBoundary(
  () => import('@/features/stats/components/FactorStatsPanel'),
  '评测报告',
);

/** Tab key → human-readable label, single source of truth. */
const TABS = [
  { key: 'overview',   label: '因子概览' },
  { key: 'subscribe',  label: '信号订阅' },
  { key: 'evaluation', label: '评测报告' },
] as const;
type TabKey = (typeof TABS)[number]['key'];

export function FactorHub() {
  const [tab, setTab] = useState<TabKey>('overview');

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      <Box
        sx={{
          display: 'flex',
          alignItems: 'center',
          gap: 1.5,
          px: 2,
          py: 1,
          borderBottom: `1px solid ${COLORS.borderColor}`,
          bgcolor: COLORS.bgSecondary,
          flexShrink: 0,
        }}
      >
        <Typography sx={{ fontSize: 14, fontWeight: 600 }}>因子中心</Typography>
        <Typography sx={{ fontSize: 11, color: COLORS.textMuted }}>
          概览 · 订阅 · 评测 一体化
        </Typography>
      </Box>

      <Tabs
        value={tab}
        onChange={(_, v: TabKey) => setTab(v)}
        variant="scrollable"
        scrollButtons="auto"
        sx={{
          minHeight: 36,
          borderBottom: `1px solid ${COLORS.borderColor}`,
          bgcolor: COLORS.bgSecondary,
          flexShrink: 0,
          '& .MuiTab-root': { minHeight: 36, py: 0.5, fontSize: 12, textTransform: 'none' },
          '& .MuiTabs-indicator': { backgroundColor: COLORS.accentPrimary, height: 2 },
        }}
      >
        {TABS.map((t) => (
          <Tab key={t.key} value={t.key} label={t.label} />
        ))}
      </Tabs>

      <Box sx={{ flex: 1, overflow: 'auto', p: 2 }}>
        {tab === 'overview' && <FactorOverviewTab />}
        {tab === 'subscribe' && <SignalSubscribeTab />}
        {tab === 'evaluation' && <EvaluationReportTab />}
      </Box>
    </Box>
  );
}

export default FactorHub;
