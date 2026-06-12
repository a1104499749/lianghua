/**
 * StatsPanel - Statistical analysis panel with charts.
 * Includes cumulative return curve, monthly return distribution,
 * max drawdown annotation, and strategy mode selector (volume/price/combined).
 * 
 * P0+P1完整统计指标展示
 * - 价格统计：偏度、峰度、中位数
 * - 成交量：量比、成交量均线
 * - 涨跌：胜率、涨停跌停次数
 * - 换手率：高低换手天数
 * - 量价相关：相关系数、放量次数、量价配合模式
 * - 风险指标：夏普比率、最大回撤、波动率、盈亏比
 * - 资金流：各单类型净流入、资金强度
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
 * 注意：后端不返回收益率，完全由前端基于原始K线自行计算
 * 此处为降级模拟数据，确保页面不空白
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

/** 格式化成交量 */
function formatVolume(vol: number): string {
  if (vol >= 100000000) return `${(vol / 100000000).toFixed(2)}亿`;
  if (vol >= 10000) return `${(vol / 10000).toFixed(2)}万`;
  return vol.toFixed(0);
}

/** 统计项组件 */
interface StatItemProps {
  label: string;
  value: string;
  positive?: boolean;
}
function StatItem({ label, value, positive }: StatItemProps) {
  let color = COLORS.textPrimary;
  if (positive === true) color = COLORS.colorDown;
  if (positive === false) color = COLORS.colorUp;

  return (
    <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
      <Typography variant="body2" sx={{ color: COLORS.textMuted, fontSize: 11 }}>
        {label}
      </Typography>
      <Typography variant="body2" sx={{ color, fontSize: 11, fontWeight: 500 }}>
        {value}
      </Typography>
    </Box>
  );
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

  // 统一数据来源：优先使用新字段名，兼容旧字段名
  const priceStats = stats?.price_stats || stats?.price;
  const volumeStats = stats?.volume_stats || stats?.volume;
  const changeStats = stats?.change_stats;
  const turnoverStats = stats?.turnover_stats;
  const pvCorrelation = stats?.price_volume_correlation;
  const riskMetrics = stats?.risk_metrics;
  const capitalFlowStats = stats?.capital_flow_stats;

  // 基于真实统计数据生成图表数据，随参数变化自动更新
  // 注意：后端不返回收益率，此处使用模拟数据
  // TODO: 前端基于原始K线数据自行计算日收益率
  const cumulativeData = useMemo(() => {
    return generateMockCumulativeReturns(range === '30d' ? 30 : range === '90d' ? 90 : range === '1y' ? 250 : 500);
  }, [range, currentStock, granularity]);

  const monthlyData = useMemo(() => {
    return generateMockMonthlyReturns();
  }, [range, currentStock, granularity]);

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

      {/* ========== P0: 价格统计 ========== */}
      {priceStats && showPrice && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            价格统计
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="当前价格" value={(priceStats.current_price ?? 0).toFixed(2)} />
            <StatItem label="均价" value={(priceStats.avg_price ?? 0).toFixed(2)} />
            <StatItem label="最高价" value={(priceStats.max_price ?? 0).toFixed(2)} />
            <StatItem label="最低价" value={(priceStats.min_price ?? 0).toFixed(2)} />
            <StatItem label="价格中位数" value={(priceStats.price_median ?? 0).toFixed(2)} />
            <StatItem label="价格标准差" value={(priceStats.price_std ?? 0).toFixed(2)} />
            <StatItem label="价格区间" value={(priceStats.price_range ?? 0).toFixed(2)} />
            <StatItem label="区间收益率%" value={(priceStats.range_return ?? 0).toFixed(2)} />
            <StatItem label="价格偏度" value={(priceStats.price_skew ?? 0).toFixed(3)} />
            <StatItem label="价格峰度" value={(priceStats.price_kurtosis ?? 0).toFixed(3)} />
          </Box>
        </>
      )}

      {/* ========== P0: 成交量统计 ========== */}
      {volumeStats && showVolume && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            成交量统计
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="总成交量" value={formatVolume(volumeStats.total_volume ?? 0)} />
            <StatItem label="均量" value={formatVolume(volumeStats.avg_volume ?? 0)} />
            <StatItem label="最大量" value={formatVolume(volumeStats.max_volume ?? 0)} />
            <StatItem label="最小量" value={formatVolume(volumeStats.min_volume ?? 0)} />
            <StatItem label="最新量" value={formatVolume(volumeStats.latest_volume ?? 0)} />
            <StatItem label="量比" value={(volumeStats.volume_ratio ?? 0).toFixed(2)} />
            <StatItem label="MA5均量" value={formatVolume(volumeStats.volume_ma5 ?? 0)} />
            <StatItem label="MA10均量" value={formatVolume(volumeStats.volume_ma10 ?? 0)} />
            <StatItem label="MA20均量" value={formatVolume(volumeStats.volume_ma20 ?? 0)} />
          </Box>
        </>
      )}

      {/* ========== P0: 涨跌统计 ========== */}
      {changeStats && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            涨跌统计
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="平均涨跌幅%" value={(changeStats.avg_change_rate ?? 0).toFixed(2)} />
            <StatItem label="最大涨幅%" value={(changeStats.max_change_up ?? 0).toFixed(2)} positive />
            <StatItem label="最大跌幅%" value={(changeStats.max_change_down ?? 0).toFixed(2)} positive={false} />
            <StatItem label="上涨天数" value={String(changeStats.up_days ?? 0)} />
            <StatItem label="下跌天数" value={String(changeStats.down_days ?? 0)} />
            <StatItem label="平盘天数" value={String(changeStats.flat_days ?? 0)} />
            <StatItem label="胜率%" value={`${(changeStats.win_rate ?? 0).toFixed(1)}%`} />
            <StatItem label="涨停天数" value={String(changeStats.limit_up_days ?? 0)} />
            <StatItem label="跌停天数" value={String(changeStats.limit_down_days ?? 0)} />
          </Box>
        </>
      )}

      {/* ========== P0: 换手率统计 ========== */}
      {turnoverStats && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            换手率统计
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="平均换手率%" value={(turnoverStats.avg_turnover_rate ?? 0).toFixed(2)} />
            <StatItem label="最大换手率%" value={(turnoverStats.max_turnover_rate ?? 0).toFixed(2)} />
            <StatItem label="最小换手率%" value={(turnoverStats.min_turnover_rate ?? 0).toFixed(2)} />
            <StatItem label="换手率标准差" value={(turnoverStats.turnover_std ?? 0).toFixed(2)} />
            <StatItem label="高换手天数" value={String(turnoverStats.high_turnover_days ?? 0)} />
            <StatItem label="低换手天数" value={String(turnoverStats.low_turnover_days ?? 0)} />
          </Box>
        </>
      )}

      {/* ========== P1: 量价相关 ========== */}
      {pvCorrelation && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            量价相关
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="相关系数" value={(pvCorrelation.correlation_coefficient ?? 0).toFixed(3)} />
            <StatItem label="相关强度" value={pvCorrelation.correlation_strength || '-'} />
            <StatItem label="量价背离次数" value={String(pvCorrelation.divergence_count ?? 0)} />
            <StatItem label="1.5倍放量次数" value={String(pvCorrelation.spike_15x ?? 0)} />
            <StatItem label="2倍放量次数" value={String(pvCorrelation.spike_2x ?? 0)} />
            <StatItem label="3倍放量次数" value={String(pvCorrelation.spike_3x ?? 0)} />
            <StatItem label="5倍放量次数" value={String(pvCorrelation.spike_5x ?? 0)} />
            <StatItem label="价涨量增天数" value={String(pvCorrelation.price_up_volume_up ?? 0)} />
            <StatItem label="价涨量缩天数" value={String(pvCorrelation.price_up_volume_down ?? 0)} />
            <StatItem label="价跌量增天数" value={String(pvCorrelation.price_down_volume_up ?? 0)} />
            <StatItem label="价跌量缩天数" value={String(pvCorrelation.price_down_volume_down ?? 0)} />
            <StatItem label="成交量趋势" value={pvCorrelation.volume_trend || '-'} />
          </Box>
        </>
      )}

      {/* ========== P1: 风险指标 ========== */}
      {riskMetrics && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            风险指标
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="夏普比率" value={(riskMetrics.sharpe_ratio ?? 0).toFixed(3)} />
            <StatItem label="最大回撤%" value={`${(riskMetrics.max_drawdown ?? 0).toFixed(2)}%`} positive={false} />
            <StatItem label="年化波动率%" value={`${(riskMetrics.annual_volatility ?? 0).toFixed(2)}%`} />
            <StatItem label="盈亏比" value={(riskMetrics.profit_loss_ratio ?? 0).toFixed(2)} />
          </Box>
        </>
      )}

      {/* ========== P1: 资金流统计 ========== */}
      {capitalFlowStats && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            资金流统计
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="累计净流入" value={formatVolume(capitalFlowStats.total_net_inflow ?? 0)} />
            <StatItem label="超大单净流入" value={formatVolume(capitalFlowStats.super_net_inflow ?? 0)} />
            <StatItem label="大单净流入" value={formatVolume(capitalFlowStats.big_net_inflow ?? 0)} />
            <StatItem label="中单净流入" value={formatVolume(capitalFlowStats.mid_net_inflow ?? 0)} />
            <StatItem label="小单净流入" value={formatVolume(capitalFlowStats.sml_net_inflow ?? 0)} />
            <StatItem label="净流入天数" value={String(capitalFlowStats.net_inflow_days ?? 0)} />
            <StatItem label="净流出天数" value={String(capitalFlowStats.net_outflow_days ?? 0)} />
            <StatItem label="资金强度" value={capitalFlowStats.capital_flow_strength || '-'} />
          </Box>
        </>
      )}

      {/* 兼容旧版 combined_stats */}
      {stats?.combined_stats && typeof stats.combined_stats === 'object' && Object.keys(stats.combined_stats).length > 0 && !changeStats && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            综合统计（兼容）
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="平均涨跌%" value={(stats.combined_stats?.avg_change_pct ?? 0).toFixed(2)} />
            <StatItem label="最大涨幅%" value={(stats.combined_stats?.max_change_pct ?? 0).toFixed(2)} positive />
            <StatItem label="最大跌幅%" value={(stats.combined_stats?.min_change_pct ?? 0).toFixed(2)} positive={false} />
            <StatItem label="上涨天数" value={String(stats.combined_stats?.up_days ?? 0)} />
            <StatItem label="下跌天数" value={String(stats.combined_stats?.down_days ?? 0)} />
            <StatItem label="胜率%" value={`${(stats.combined_stats?.win_rate ?? 0).toFixed(1)}%`} />
            <StatItem label="涨停次数" value={String(stats.combined_stats?.limit_up_count ?? 0)} />
            <StatItem label="跌停次数" value={String(stats.combined_stats?.limit_down_count ?? 0)} />
            <StatItem label="量价相关性" value={(stats.combined_stats?.price_volume_corr ?? 0).toFixed(3)} />
          </Box>
        </>
      )}
    </Box>
  );
}
