/**
 * StatsPanel - Statistical analysis panel with charts.
 * Includes cumulative return curve, monthly return distribution,
 * max drawdown annotation, and strategy mode selector (volume/price/combined).
 *
 * TODO: 替换为真实 API 后端就绪后移除 mock 数据
 */

import { useState, useMemo } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Divider from '@mui/material/Divider';
import Chip from '@mui/material/Chip';
import CircularProgress from '@mui/material/CircularProgress';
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
import { useStockStats } from '../hooks/useStats';
import GranularitySelector from './GranularitySelector';
import type { GranularityType, TimeRangePreset } from '@/types/common';

/** Strategy mode for filtering which statistics sections to display */
type StatsMode = 'combined' | 'volume' | 'price';

const STATS_MODES: { value: StatsMode; label: string }[] = [
  { value: 'combined', label: '综合' },
  { value: 'volume', label: '量统计' },
  { value: 'price', label: '价统计' },
];

/** Quick time period presets for the strategy header */
const TIME_PERIODS: { value: TimeRangePreset; label: string }[] = [
  { value: '30d', label: '近30天' },
  { value: '90d', label: '近90天' },
  { value: '1y', label: '近1年' },
  { value: '3y', label: '全部' },
];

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

/**
 * Generate mock cumulative returns (N days).
 * Returns labels, values (in %), and max drawdown info.
 *
 * TODO: 替换为真实 API 后端就绪后移除 mock 数据
 */
function generateMockCumulativeReturns(days: number) {
  const labels: string[] = [];
  const values: number[] = [];

  let cumulative = 0;
  let peak = 0;
  let peakIdx = 0;
  let maxDD = 0;
  let ddPeakIdx = 0;
  let ddTroughIdx = 0;

  const now = new Date();
  for (let i = days; i >= 0; i--) {
    const idx = days - i; // array index (0-based)
    const d = new Date(now);
    d.setDate(d.getDate() - i);
    labels.push(`${d.getMonth() + 1}/${d.getDate()}`);

    const dailyReturn = (Math.random() - 0.48) * 0.025; // Slight positive bias
    cumulative += dailyReturn;
    const pctVal = Number((cumulative * 100).toFixed(2));
    values.push(pctVal);

    // Track running peak (in %)
    if (pctVal > peak) {
      peak = pctVal;
      peakIdx = idx;
    }

    // Track max drawdown
    const dd = peak - pctVal;
    if (dd > maxDD) {
      maxDD = dd;
      ddPeakIdx = peakIdx;
      ddTroughIdx = idx;
    }
  }

  return {
    labels,
    values,
    maxDrawdown: {
      start: ddPeakIdx,
      end: ddTroughIdx,
      value: Number(maxDD.toFixed(2)),
    },
  };
}

/** Generate mock monthly returns (12 months) */
function generateMockMonthlyReturns(): { labels: string[]; values: number[] } {
  const months = ['1月', '2月', '3月', '4月', '5月', '6月', '7月', '8月', '9月', '10月', '11月', '12月'];
  const values = months.map(() => Number(((Math.random() - 0.35) * 15).toFixed(1)));
  return { labels: months, values };
}

export default function StatsPanel() {
  const currentStock = useStockStore((s) => s.currentStock);
  const [granularity, setGranularity] = useState<GranularityType>('K_DAY');
  const [range, setRange] = useState<TimeRangePreset>('90d');
  const [statsMode, setStatsMode] = useState<StatsMode>('combined');

  const { data: stats, isLoading, error } = useStockStats(currentStock, { granularity, range });


  // Determine which sections to show based on statsMode
  const showPrice = statsMode === 'combined' || statsMode === 'price';
  const showVolume = statsMode === 'combined' || statsMode === 'volume';

  // Generate mock chart data (stable per session)
  const cumulativeData = useMemo(() => generateMockCumulativeReturns(90), []);
  const monthlyData = useMemo(() => generateMockMonthlyReturns(), []);

  // Cumulative return chart config
  const cumulativeChartData = useMemo(() => {
    const lastVal = cumulativeData.values[cumulativeData.values.length - 1];
    const mainColor = lastVal >= 0 ? COLORS.colorDown : COLORS.colorUp;
    const { start, end } = cumulativeData.maxDrawdown;

    return {
      labels: cumulativeData.labels,
      datasets: [
        {
          label: '累计收益 (%)',
          data: cumulativeData.values,
          borderColor: mainColor,
          backgroundColor: `${mainColor}22`,
          fill: true,
          tension: 0.3,
          pointRadius: 0,
          borderWidth: 1.5,
        },
        // Max drawdown annotation zone
        {
          label: '最大回撤区域',
          data: cumulativeData.values.map((v, i) =>
            i >= start && i <= end ? v : null,
          ),
          borderColor: `${COLORS.colorUp}88`,
          backgroundColor: `${COLORS.colorUp}18`,
          fill: true,
          pointRadius: 0,
          borderWidth: 1,
          borderDash: [4, 4],
        },
      ],
    };
  }, [cumulativeData]);

  const cumulativeChartOptions = useMemo(
    () => ({
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          display: true,
          labels: { color: COLORS.textMuted, font: { size: 9 }, boxWidth: 10, padding: 8 },
        },
        tooltip: {
          backgroundColor: COLORS.bgSecondary,
          titleColor: COLORS.textPrimary,
          bodyColor: COLORS.textSecondary,
          borderColor: COLORS.borderColor,
          borderWidth: 1,
          callbacks: {
            label: (ctx: any) => `${ctx.parsed.y.toFixed(2)}%`,
          },
        },
      },
      scales: {
        x: {
          ticks: { color: COLORS.textMuted, font: { size: 8 }, maxTicksLimit: 10, maxRotation: 0 },
          grid: { color: COLORS.borderColor },
          border: { display: false },
        },
        y: {
          ticks: {
            color: COLORS.textMuted,
            font: { size: 8 },
            callback: (v: number) => `${v.toFixed(1)}%`,
          },
          grid: { color: COLORS.borderColor },
          border: { display: false },
        },
      },
    }),
    [],
  );

  // Monthly returns bar chart config
  const monthlyChartData = useMemo(
    () => ({
      labels: monthlyData.labels,
      datasets: [
        {
          label: '月度收益 (%)',
          data: monthlyData.values,
          backgroundColor: monthlyData.values.map((v) =>
            v >= 0 ? `${COLORS.colorDown}88` : `${COLORS.colorUp}88`,
          ),
          borderColor: monthlyData.values.map((v) =>
            v >= 0 ? COLORS.colorDown : COLORS.colorUp,
          ),
          borderWidth: 0.5,
          borderRadius: 2,
        },
      ],
    }),
    [monthlyData],
  );

  const monthlyChartOptions = useMemo(
    () => ({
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
          callbacks: {
            label: (ctx: any) => `${ctx.parsed.y.toFixed(1)}%`,
          },
        },
      },
      scales: {
        x: {
          ticks: { color: COLORS.textMuted, font: { size: 8 } },
          grid: { display: false },
          border: { display: false },
        },
        y: {
          ticks: {
            color: COLORS.textMuted,
            font: { size: 8 },
            callback: (v: number) => `${v.toFixed(1)}%`,
          },
          grid: { color: COLORS.borderColor },
          border: { display: false },
        },
      },
    }),
    [],
  );

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
        统计分析
      </Typography>

      {/* Strategy mode selector (volume / price / combined) */}
      <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
        {STATS_MODES.map((mode) => (
          <Chip
            key={mode.value}
            label={mode.label}
            size="small"
            variant={statsMode === mode.value ? 'filled' : 'outlined'}
            onClick={() => setStatsMode(mode.value)}
            sx={{
              fontSize: 11,
              height: 26,
              bgcolor: statsMode === mode.value ? `${COLORS.accentPrimary}30` : 'transparent',
              color: statsMode === mode.value ? COLORS.accentPrimary : COLORS.textSecondary,
              borderColor: COLORS.borderColor,
              '&:hover': { bgcolor: `${COLORS.accentPrimary}15` },
            }}
          />
        ))}
      </Box>

      {/* Quick time period selector */}
      <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
        {TIME_PERIODS.map((tp) => (
          <Chip
            key={tp.value}
            label={tp.label}
            size="small"
            variant={range === tp.value ? 'filled' : 'outlined'}
            onClick={() => setRange(tp.value)}
            sx={{
              fontSize: 11,
              height: 26,
              bgcolor: range === tp.value ? `${COLORS.accentSecondary}30` : 'transparent',
              color: range === tp.value ? COLORS.accentSecondary : COLORS.textSecondary,
              borderColor: COLORS.borderColor,
              '&:hover': { bgcolor: `${COLORS.accentSecondary}15` },
            }}
          />
        ))}
      </Box>

      <GranularitySelector
        granularity={granularity}
        onGranularityChange={setGranularity}
        range={range}
        onRangeChange={setRange}
      />

      {isLoading && (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 3 }}>
          <CircularProgress size={24} />
        </Box>
      )}

      {error && (
        <Typography variant="body2" sx={{ color: COLORS.colorUp, fontSize: 12, textAlign: 'center' }}>
          加载失败: {(error as Error)?.message || '未知错误'}
        </Typography>
      )}

      {!currentStock && !isLoading && (
        <Typography variant="body2" sx={{ color: COLORS.textMuted, textAlign: 'center', py: 2 }}>
          请先选择股票
        </Typography>
      )}

      {/* Cumulative return curve */}
      <Divider />
      <Box>
        <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 1 }}>
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            累计收益率曲线
          </Typography>
          <Typography variant="caption" sx={{ color: COLORS.colorUp, fontSize: 10 }}>
            最大回撤: {cumulativeData.maxDrawdown.value}%
          </Typography>
        </Box>
        <Box sx={{ height: 150 }}>
          <Line data={cumulativeChartData} options={cumulativeChartOptions as any} />
        </Box>
      </Box>

      {/* Monthly return distribution */}
      <Divider />
      <Box>
        <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12, mb: 1 }}>
          月度收益分布
        </Typography>
        <Box sx={{ height: 140 }}>
          <Bar data={monthlyChartData} options={monthlyChartOptions as any} />
        </Box>
      </Box>

      {stats?.price && (
        <>
          {/* Price Stats - shown when mode is combined or price */}
          {showPrice && (
            <>
              <Divider />
              <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
                价格统计
              </Typography>
              <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
                <StatItem label="当前价格" value={(stats.price.current_price ?? 0).toFixed(2)} />
                <StatItem label="最高价" value={(stats.price.high_price ?? 0).toFixed(2)} />
                <StatItem label="最低价" value={(stats.price.low_price ?? 0).toFixed(2)} />
                <StatItem label="均价" value={(stats.price.avg_price ?? 0).toFixed(2)} />
                <StatItem label="振幅" value={`${(stats.price.price_range_pct ?? 0).toFixed(2)}%`} />
                <StatItem label="价格区间" value={(stats.price.price_range ?? 0).toFixed(2)} />
              </Box>
            </>
          )}

          {/* Volume Stats - shown when mode is combined or volume */}
          {showVolume && stats.volume && (
            <>
              <Divider />
              <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
                成交量统计
              </Typography>
              <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
                <StatItem label="均量" value={formatVolume(stats.volume.avg_volume ?? 0)} />
                <StatItem label="最大量" value={formatVolume(stats.volume.max_volume ?? 0)} />
                <StatItem label="最小量" value={formatVolume(stats.volume.min_volume ?? 0)} />
                <StatItem label="量比" value={(stats.volume.volume_ratio ?? 0).toFixed(2)} />
              </Box>
            </>
          )}

          {(showPrice || showVolume) && stats.anomalies && (
            <>
              <Divider />
              <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
                异常检测
              </Typography>
              <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
                <StatItem label="总异常" value={String(stats.anomalies.total_anomalies ?? 0)} />
                <StatItem label="背离信号" value={String(stats.anomalies.divergence_count ?? 0)} />
                <StatItem label="极端量" value={String(stats.anomalies.extreme_volume_count ?? 0)} />
                <StatItem label="价格突变" value={String(stats.anomalies.price_spike_count ?? 0)} />
              </Box>
            </>
          )}

          {/* Bull/Bear Signals */}
          {((stats.bull_signals?.length ?? 0) > 0 || (stats.bear_signals?.length ?? 0) > 0) && (
            <>
              <Divider />
              <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
                信号
              </Typography>
              {(stats.bull_signals ?? []).map((s, i) => (
                <Typography key={`bull-${i}`} variant="body2" sx={{ color: COLORS.colorDown, fontSize: 11 }}>
                  {s}
                </Typography>
              ))}
              {(stats.bear_signals ?? []).map((s, i) => (
                <Typography key={`bear-${i}`} variant="body2" sx={{ color: COLORS.colorUp, fontSize: 11 }}>
                  {s}
                </Typography>
              ))}
            </>
          )}
        </>
      )}

      {/* Combined Stats */}
      {stats?.combined_stats && typeof stats.combined_stats === 'object' && Object.keys(stats.combined_stats).length > 0 && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            综合统计
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="平均涨跌%" value={(stats.combined_stats?.avg_change_pct ?? 0).toFixed(2)} />
            <StatItem label="最大涨幅%" value={(stats.combined_stats?.max_change_pct ?? 0).toFixed(2)} positive />
            <StatItem label="最大跌幅%" value={(stats.combined_stats?.min_change_pct ?? 0).toFixed(2)} positive={false} />
            <StatItem label="上涨天数" value={String(stats.combined_stats?.up_days ?? 0)} />
            <StatItem label="下跌天数" value={String(stats.combined_stats?.down_days ?? 0)} />
            <StatItem label="平盘天数" value={String(stats.combined_stats?.flat_days ?? 0)} />
            <StatItem label="胜率%" value={(stats.combined_stats?.win_rate ?? 0).toFixed(1)} />
            <StatItem label="涨停次数" value={String(stats.combined_stats?.limit_up_count ?? 0)} />
            <StatItem label="跌停次数" value={String(stats.combined_stats?.limit_down_count ?? 0)} />
            <StatItem label="换手率均值%" value={(stats.combined_stats?.turn_over_rate_avg ?? 0).toFixed(2)} />
            <StatItem label="量价相关性" value={(stats.combined_stats?.price_volume_corr ?? 0).toFixed(3)} />
          </Box>
        </>
      )}

      {/* Turnover Stats */}
      {stats?.turnover_stats && typeof stats.turnover_stats === 'object' && Object.keys(stats.turnover_stats).length > 0 && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            换手率统计
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="平均换手率%" value={(stats.turnover_stats?.avg_turnover_rate ?? 0).toFixed(2)} />
            <StatItem label="最大换手率%" value={(stats.turnover_stats?.max_turnover_rate ?? 0).toFixed(2)} />
            <StatItem label="最小换手率%" value={(stats.turnover_stats?.min_turnover_rate ?? 0).toFixed(2)} />
            <StatItem label="换手率标准差" value={(stats.turnover_stats?.std_turnover_rate ?? 0).toFixed(2)} />
            <StatItem label="高换手天数" value={String(stats.turnover_stats?.high_turnover_days ?? 0)} />
            <StatItem label="低换手天数" value={String(stats.turnover_stats?.low_turnover_days ?? 0)} />
          </Box>
        </>
      )}

      {/* Limit Up/Down Stats */}
      {stats?.limit_up_stats && typeof stats.limit_up_stats === 'object' && Object.keys(stats.limit_up_stats).length > 0 && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            涨跌停统计
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="涨停次数" value={String(stats.limit_up_stats?.total_limit_up ?? 0)} />
            <StatItem label="跌停次数" value={String(stats.limit_up_stats?.total_limit_down ?? 0)} />
          </Box>
        </>
      )}

      {/* Risk Metrics */}
      {stats?.risk_metrics && typeof stats.risk_metrics === 'object' && Object.keys(stats.risk_metrics).length > 0 && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            风险指标
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="Sharpe比率" value={stats.risk_metrics?.sharpe_ratio != null ? stats.risk_metrics.sharpe_ratio.toFixed(2) : 'N/A'} />
            <StatItem label="最大回撤%" value={(stats.risk_metrics?.max_drawdown ?? 0).toFixed(2)} positive={false} />
            <StatItem label="波动率%" value={(stats.risk_metrics?.volatility ?? 0).toFixed(2)} />
          </Box>
        </>
      )}
    </Box>
  );
}

function StatItem({ label, value, positive }: { label: string; value: string; positive?: boolean }) {
  return (
    <Box sx={{ p: 0.75, borderRadius: 1, bgcolor: COLORS.bgCard }}>
      <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, display: 'block' }}>
        {label}
      </Typography>
      <Typography
        variant="body2"
        sx={{
          fontWeight: 500,
          fontSize: 12,
          color: positive === true ? COLORS.colorDown : positive === false ? COLORS.colorUp : COLORS.textPrimary,
        }}
      >
        {value}
      </Typography>
    </Box>
  );
}

function formatVolume(v: number): string {
  if (v >= 1e8) return `${(v / 1e8).toFixed(2)}亿`;
  if (v >= 1e4) return `${(v / 1e4).toFixed(2)}万`;
  return v.toFixed(0);
}

function formatMoney(v: number): string {
  if (Math.abs(v) >= 1e8) return `${(v / 1e8).toFixed(2)}亿`;
  if (Math.abs(v) >= 1e4) return `${(v / 1e4).toFixed(2)}万`;
  return v.toFixed(2);
}
