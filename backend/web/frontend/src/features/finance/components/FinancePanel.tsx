/**
 * FinancePanel - Financial data panel with trend charts.
 * Income statement, balance sheet, cash flow, company overview,
 * plus Chart.js trend visualization for revenue/profit/cashflow/EPS.
 *
 * TODO: 替换为真实 API 后端就绪后移除 mock 数据
 */

import { useState } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import Divider from '@mui/material/Divider';
import Chip from '@mui/material/Chip';
import Table from '@mui/material/Table';
import TableBody from '@mui/material/TableBody';
import TableCell from '@mui/material/TableCell';
import TableContainer from '@mui/material/TableContainer';
import TableHead from '@mui/material/TableHead';
import TableRow from '@mui/material/TableRow';
import Paper from '@mui/material/Paper';
import ToggleButton from '@mui/material/ToggleButton';
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup';
import SyncIcon from '@mui/icons-material/Sync';
import { Line, Bar } from 'react-chartjs-2';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  Filler,
  Title,
  Tooltip,
  Legend,
} from 'chart.js';
import { COLORS } from '@/config/constants';
import { useStockStore } from '@/stores/useStockStore';
import { useFinanceOverview, useIncome, useBalance, useCashflow, useProfile, useSyncFinance } from '../hooks/useFinance';
import type { IncomeStatement, BalanceSheet, CashFlowStatement } from '@/types/finance';
import type { FinanceChartType, FinanceTrendPoint } from '@/types/finance';

// Register Chart.js components
ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  Filler,
  Title,
  Tooltip,
  Legend,
);

type TabType = 'overview' | 'income' | 'balance' | 'cashflow' | 'profile' | 'trend';

/**
 * Generate mock financial trend data (12 months).
 * TODO: 替换为真实 API 后端就绪后移除 mock 数据
 */
function generateMockTrendData(): Record<FinanceChartType, FinanceTrendPoint[]> {
  const months = [
    '2024-01', '2024-02', '2024-03', '2024-04', '2024-05', '2024-06',
    '2024-07', '2024-08', '2024-09', '2024-10', '2024-11', '2024-12',
  ];

  // Revenue trend: seasonal growth pattern
  const revenue: FinanceTrendPoint[] = months.map((label, i) => ({
    label,
    value: 380 + i * 12 + Math.sin(i * 0.8) * 20,
    secondary_value: 380 + i * 10 + Math.cos(i * 0.6) * 15,
  }));

  // Profit trend: similar pattern with different scale
  const profit: FinanceTrendPoint[] = months.map((label, i) => ({
    label,
    value: 85 + i * 3.5 + Math.sin(i * 0.8) * 8,
    secondary_value: 80 + i * 2.8 + Math.cos(i * 0.6) * 6,
  }));

  // Cashflow trend
  const cashflow: FinanceTrendPoint[] = months.map((label, i) => ({
    label,
    value: 45 + Math.sin(i * 1.2) * 15,
  }));

  // EPS trend
  const eps: FinanceTrendPoint[] = months.map((label, i) => ({
    label,
    value: 12.5 + i * 0.3 + Math.sin(i * 0.5) * 1.2,
  }));

  return { revenue, profit, cashflow, eps };
}

const MOCK_TREND_DATA = generateMockTrendData();

const TREND_CHART_LABELS: Record<FinanceChartType, string> = {
  revenue: '营业收入',
  profit: '净利润',
  cashflow: '现金流',
  eps: '每股收益',
};

export default function FinancePanel() {
  const currentStock = useStockStore((s) => s.currentStock);
  const [activeTab, setActiveTab] = useState<TabType>('overview');
  const [chartType, setChartType] = useState<FinanceChartType>('revenue');
  const [chartStyle, setChartStyle] = useState<'line' | 'bar' | 'area'>('line');
  const syncFinance = useSyncFinance();

  const { data: overview, isLoading } = useFinanceOverview(currentStock);
  const { data: income } = useIncome(currentStock);
  const { data: balance } = useBalance(currentStock);
  const { data: cashflow } = useCashflow(currentStock);
  const { data: profile } = useProfile(currentStock);

  const tabs: { value: TabType; label: string }[] = [
    { value: 'overview', label: '总览' },
    { value: 'income', label: '利润表' },
    { value: 'balance', label: '资产负债' },
    { value: 'cashflow', label: '现金流' },
    { value: 'profile', label: '公司概况' },
    { value: 'trend', label: '趋势图' },
  ];

  // Prepare chart data
  const trendData = MOCK_TREND_DATA[chartType];
  const chartData = {
    labels: trendData.map((d) => d.label.slice(5)), // Show MM only
    datasets: [
      {
        label: TREND_CHART_LABELS[chartType],
        data: trendData.map((d) => d.value),
        borderColor: COLORS.accentPrimary,
        backgroundColor: chartStyle === 'bar'
          ? `${COLORS.accentPrimary}88`
          : chartStyle === 'area'
            ? [`${COLORS.accentPrimary}44`, `${COLORS.accentPrimary}08`]
            : COLORS.accentPrimary,
        fill: chartStyle === 'area',
        tension: 0.3,
        pointRadius: 2,
        pointHoverRadius: 5,
        borderWidth: 1.5,
      },
    ],
  };

  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { display: false },
      tooltip: {
        backgroundColor: COLORS.bgSecondary,
        titleColor: COLORS.textPrimary,
        bodyColor: COLORS.textSecondary,
        borderColor: COLORS.borderColor,
        borderWidth: 1,
      },
    },
    scales: {
      x: {
        ticks: { color: COLORS.textMuted, font: { size: 9 } },
        grid: { color: COLORS.borderColor, drawBorder: false },
      },
      y: {
        ticks: {
          color: COLORS.textMuted,
          font: { size: 9 },
          callback: (v: number) => chartType === 'eps' ? v.toFixed(1) : `${(v / 100).toFixed(1)}亿`,
        },
        grid: { color: COLORS.borderColor, drawBorder: false },
      },
    },
  };

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
          财务数据
        </Typography>
        <Button
          size="small"
          startIcon={<SyncIcon />}
          onClick={() => currentStock && syncFinance.mutate(currentStock)}
          disabled={!currentStock || syncFinance.isPending}
          sx={{ fontSize: 11 }}
        >
          同步
        </Button>
      </Box>

      {/* Tabs */}
      <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
        {tabs.map((tab) => (
          <Chip
            key={tab.value}
            label={tab.label}
            size="small"
            variant={activeTab === tab.value ? 'filled' : 'outlined'}
            color={activeTab === tab.value ? 'primary' : 'default'}
            onClick={() => setActiveTab(tab.value)}
            sx={{ fontSize: 11 }}
          />
        ))}
      </Box>

      <Divider />

      {/* Overview Tab */}
      {activeTab === 'overview' && (
        <Box>
          {isLoading ? (
            <Typography variant="body2" sx={{ color: COLORS.textMuted, textAlign: 'center' }}>
              加载中...
            </Typography>
          ) : overview ? (
            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
              <Typography variant="subtitle2" sx={{ fontSize: 13, fontWeight: 600 }}>
                {overview.name} ({overview.code})
              </Typography>
              {overview.profile && (
                <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
                  <MiniCard label="行业" value={overview.profile.industry || '-'} />
                  <MiniCard label="PE" value={overview.profile.pe_ratio?.toFixed(2) ?? '-'} />
                  <MiniCard label="PB" value={overview.profile.pb_ratio?.toFixed(2) ?? '-'} />
                  <MiniCard label="股息率" value={overview.profile.dividend_yield ? `${(overview.profile.dividend_yield * 100).toFixed(2)}%` : '-'} />
                  <MiniCard label="总市值" value={formatMoney(overview.profile.market_cap)} />
                  <MiniCard label="总股本" value={formatShares(overview.profile.total_shares)} />
                </Box>
              )}
              {overview.latest_income && (
                <>
                  <Divider />
                  <Typography variant="caption" sx={{ color: COLORS.textMuted }}>最新利润表</Typography>
                  <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
                    <MiniCard label="营业收入" value={formatMoney(overview.latest_income.revenue)} />
                    <MiniCard label="净利润" value={formatMoney(overview.latest_income.net_profit)} />
                    <MiniCard label="毛利率" value={overview.latest_income.revenue ? `${((overview.latest_income.gross_profit / overview.latest_income.revenue) * 100).toFixed(1)}%` : '-'} />
                    <MiniCard label="EPS" value={overview.latest_income.basic_eps?.toFixed(3) ?? '-'} />
                  </Box>
                </>
              )}
            </Box>
          ) : (
            <EmptyText text="暂无财务数据，请先同步" />
          )}
        </Box>
      )}

      {/* Trend Chart Tab */}
      {activeTab === 'trend' && (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
          {/* Chart type selector */}
          <ToggleButtonGroup
            value={chartType}
            exclusive
            onChange={(_, v) => v && setChartType(v)}
            size="small"
            sx={{ '& .MuiToggleButton-root': { fontSize: 10, textTransform: 'none', py: 0.25, px: 1 } }}
          >
            <ToggleButton value="revenue">营收</ToggleButton>
            <ToggleButton value="profit">净利润</ToggleButton>
            <ToggleButton value="cashflow">现金流</ToggleButton>
            <ToggleButton value="eps">EPS</ToggleButton>
          </ToggleButtonGroup>

          {/* Chart style selector */}
          <ToggleButtonGroup
            value={chartStyle}
            exclusive
            onChange={(_, v) => v && setChartStyle(v)}
            size="small"
            sx={{ '& .MuiToggleButton-root': { fontSize: 10, textTransform: 'none', py: 0.25, px: 1 } }}
          >
            <ToggleButton value="line">折线</ToggleButton>
            <ToggleButton value="bar">柱状</ToggleButton>
            <ToggleButton value="area">面积</ToggleButton>
          </ToggleButtonGroup>

          {/* Chart */}
          <Box sx={{ height: 180, mt: 0.5 }}>
            {chartStyle === 'bar' ? (
              <Bar data={chartData} options={chartOptions as any} />
            ) : (
              <Line data={chartData} options={chartOptions as any} />
            )}
          </Box>

          <Typography variant="caption" sx={{ color: COLORS.textMuted, textAlign: 'center', fontSize: 10 }}>
            {TREND_CHART_LABELS[chartType]} — 近12个月趋势（mock 数据）
          </Typography>
        </Box>
      )}

      {/* Income Tab */}
      {activeTab === 'income' && (
        <FinanceTable
          data={(income ?? []) as unknown as Array<Record<string, unknown>>}
          columns={[
            { key: 'report_date', label: '报告期', format: (v) => String(v ?? '-') },
            { key: 'revenue', label: '营收', format: formatMoney },
            { key: 'net_profit', label: '净利润', format: formatMoney },
            { key: 'gross_profit', label: '毛利', format: formatMoney },
            { key: 'basic_eps', label: 'EPS', format: (v) => v != null ? Number(v).toFixed(3) : '-' },
          ]}
        />
      )}

      {/* Balance Tab */}
      {activeTab === 'balance' && (
        <FinanceTable
          data={(balance ?? []) as unknown as Array<Record<string, unknown>>}
          columns={[
            { key: 'report_date', label: '报告期', format: (v) => String(v ?? '-') },
            { key: 'total_assets', label: '总资产', format: formatMoney },
            { key: 'total_liabilities', label: '总负债', format: formatMoney },
            { key: 'shareholders_equity', label: '净资产', format: formatMoney },
            { key: 'debt_ratio', label: '资产负债率', format: (v) => v != null ? `${(Number(v) * 100).toFixed(1)}%` : '-' },
          ]}
        />
      )}

      {/* Cashflow Tab */}
      {activeTab === 'cashflow' && (
        <FinanceTable
          data={(cashflow ?? []) as unknown as Array<Record<string, unknown>>}
          columns={[
            { key: 'report_date', label: '报告期', format: (v) => String(v ?? '-') },
            { key: 'operating_cashflow', label: '经营现金流', format: formatMoney },
            { key: 'investing_cashflow', label: '投资现金流', format: formatMoney },
            { key: 'financing_cashflow', label: '筹资现金流', format: formatMoney },
            { key: 'free_cashflow', label: '自由现金流', format: formatMoney },
          ]}
        />
      )}

      {/* Profile Tab */}
      {activeTab === 'profile' && profile && (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
          <Typography variant="subtitle2" sx={{ fontSize: 13, fontWeight: 600 }}>
            {profile.name} ({profile.code})
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <MiniCard label="行业" value={profile.industry || '-'} />
            <MiniCard label="板块" value={profile.sector || '-'} />
            <MiniCard label="上市日期" value={profile.listing_date || '-'} />
            <MiniCard label="总市值" value={formatMoney(profile.market_cap)} />
            <MiniCard label="PE" value={profile.pe_ratio?.toFixed(2) ?? '-'} />
            <MiniCard label="PB" value={profile.pb_ratio?.toFixed(2) ?? '-'} />
            <MiniCard label="总股本" value={formatShares(profile.total_shares)} />
            <MiniCard label="流通股" value={formatShares(profile.circulating_shares)} />
          </Box>
          {profile.description && (
            <>
              <Divider />
              <Typography variant="caption" sx={{ color: COLORS.textMuted, lineHeight: 1.6 }}>
                {profile.description}
              </Typography>
            </>
          )}
        </Box>
      )}
    </Box>
  );
}

function FinanceTable({
  data,
  columns,
}: {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  data: any[];
  columns: { key: string; label: string; format: (v: unknown) => string }[];
}) {
  // Defensive: unwrap response envelope if data is not actually an array
  const rows = Array.isArray(data) ? data : [];
  if (rows.length === 0) {
    return <EmptyText text="暂无数据" />;
  }
  return (
    <TableContainer component={Paper} sx={{ bgcolor: COLORS.bgCard, maxHeight: 400 }}>
      <Table size="small" stickyHeader>
        <TableHead>
          <TableRow>
            {columns.map((col) => (
              <TableCell
                key={col.key}
                align="right"
                sx={{ bgcolor: COLORS.bgSecondary, color: COLORS.textSecondary, fontSize: 11, fontWeight: 600, py: 0.75 }}
              >
                {col.label}
              </TableCell>
            ))}
          </TableRow>
        </TableHead>
        <TableBody>
          {rows.map((row, i) => (
            <TableRow key={i} hover>
              {columns.map((col) => (
                <TableCell
                  key={col.key}
                  align="right"
                  sx={{ fontSize: 11, color: COLORS.textPrimary, py: 0.5 }}
                >
                  {col.format(row?.[col.key])}
                </TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  );
}

function MiniCard({ label, value }: { label: string; value: string }) {
  return (
    <Box sx={{ p: 1, borderRadius: 1, bgcolor: COLORS.bgCard }}>
      <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, display: 'block' }}>
        {label}
      </Typography>
      <Typography variant="body2" sx={{ fontWeight: 600, fontSize: 12 }}>
        {value}
      </Typography>
    </Box>
  );
}

function EmptyText({ text }: { text: string }) {
  return (
    <Typography variant="body2" sx={{ color: COLORS.textMuted, textAlign: 'center', py: 3, fontSize: 12 }}>
      {text}
    </Typography>
  );
}

function formatMoney(v: unknown): string {
  const n = Number(v);
  if (!n && n !== 0) return '-';
  if (Math.abs(n) >= 1e12) return `${(n / 1e12).toFixed(2)}万亿`;
  if (Math.abs(n) >= 1e8) return `${(n / 1e8).toFixed(2)}亿`;
  if (Math.abs(n) >= 1e4) return `${(n / 1e4).toFixed(2)}万`;
  return n.toFixed(2);
}

function formatShares(v: unknown): string {
  const n = Number(v);
  if (!n) return '-';
  if (n >= 1e8) return `${(n / 1e8).toFixed(2)}亿股`;
  if (n >= 1e4) return `${(n / 1e4).toFixed(2)}万股`;
  return `${n}股`;
}
