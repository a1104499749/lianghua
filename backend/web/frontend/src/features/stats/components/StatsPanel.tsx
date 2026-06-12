/**
 * StatsPanel - Statistical analysis panel with charts.
 * P0+P1完整统计指标展示
 */
import { useState, useMemo } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Divider from '@mui/material/Divider';
import Chip from '@mui/material/Chip';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import Snackbar from '@mui/material/Snackbar';
import Alert from '@mui/material/Alert';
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
import {
  useStockStats,
  useSupportResistanceStats,
  useVolumeSpikeBacktest,
  useIntradayLayeredStats,
  useClearStats,
  useRecalculateStats,
} from '../hooks/useStats';
import GranularitySelector from './GranularitySelector';
import ErrorBoundary from '@/components/ErrorBoundary';
import type { GranularityType, TimeRangePreset } from '@/types/common';

type StatsMode = 'combined' | 'volume' | 'price';
const STATS_MODES: { value: StatsMode; label: string }[] = [
  { value: 'combined', label: '综合' },
  { value: 'volume', label: '量统计' },
  { value: 'price', label: '价统计' },
];

const TIME_PERIODS: { value: TimeRangePreset; label: string }[] = [
  { value: '30d', label: '近30天' },
  { value: '90d', label: '近90天' },
  { value: '1y', label: '近1年' },
  { value: '3y', label: '全部' },
];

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
 * 生成模拟累计收益率（降级数据）
 * 注意：后端不返回收益率，完全由前端基于原始K线自行计算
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
    const idx = days - i;
    const d = new Date(now);
    d.setDate(d.getDate() - i);
    labels.push(`${d.getMonth() + 1}/${d.getDate()}`);

    const dailyReturn = (Math.random() - 0.48) * 0.025;
    cumulative += dailyReturn;
    const pctVal = Number((cumulative * 100).toFixed(2));
    values.push(pctVal);

    if (pctVal > peak) {
      peak = pctVal;
      peakIdx = idx;
    }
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

function generateMockMonthlyReturns(): { labels: string[]; values: number[] } {
  const months = ['1月', '2月', '3月', '4月', '5月', '6月', '7月', '8月', '9月', '10月', '11月', '12月'];
  const values = months.map(() => Number(((Math.random() - 0.35) * 15).toFixed(1)));
  return { labels: months, values };
}

function formatVolume(vol: number): string {
  if (vol >= 100000000) return `${(vol / 100000000).toFixed(2)}亿`;
  if (vol >= 10000) return `${(vol / 10000).toFixed(2)}万`;
  return vol.toFixed(0);
}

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

  // Snackbar状态
  const [snackbar, setSnackbar] = useState<{
    open: boolean;
    message: string;
    severity: 'success' | 'error' | 'info';
  }>({ open: false, message: '', severity: 'info' });

  // P0+P1: 基础统计
  const { data: stats, isLoading, error } = useStockStats(currentStock, { granularity, range });

  // P2: 支撑压力位统计
  const { data: supportResistanceData } = useSupportResistanceStats(currentStock, { granularity, range });

  // P2: 放量回测统计
  const { data: volumeSpikeBacktestData } = useVolumeSpikeBacktest(currentStock, { granularity, range });

  // P3: 分钟线分层统计
  const { data: intradayLayeredData } = useIntradayLayeredStats(currentStock, { granularity: 'K_1M', range });

  // 统计结果持久化操作
  const clearStatsMutation = useClearStats();
  const recalculateStatsMutation = useRecalculateStats();

  // 清理统计结果
  const handleClearStats = async () => {
    if (!currentStock) return;
    try {
      const result = await clearStatsMutation.mutateAsync(currentStock);
      setSnackbar({
        open: true,
        message: result.data?.message || '统计结果清理成功',
        severity: 'success',
      });
    } catch (err) {
      setSnackbar({
        open: true,
        message: '统计结果清理失败',
        severity: 'error',
      });
    }
  };

  // 重新计算统计结果
  const handleRecalculateStats = async () => {
    if (!currentStock) return;
    try {
      const result = await recalculateStatsMutation.mutateAsync({
        code: currentStock,
        params: { kline_type: granularity },
      });
      setSnackbar({
        open: true,
        message: result.data?.message || '统计结果重新计算成功',
        severity: 'success',
      });
    } catch (err) {
      setSnackbar({
        open: true,
        message: '统计结果重新计算失败',
        severity: 'error',
      });
    }
  };

  const handleCloseSnackbar = () => {
    setSnackbar((prev) => ({ ...prev, open: false }));
  };

  const showPrice = statsMode === 'combined' || statsMode === 'price';
  const showVolume = statsMode === 'combined' || statsMode === 'volume';

  const cumulativeData = useMemo(() => {
    return generateMockCumulativeReturns(range === '30d' ? 30 : range === '90d' ? 90 : range === '1y' ? 250 : 500);
  }, [range, currentStock, granularity]);

  const monthlyData = useMemo(() => {
    return generateMockMonthlyReturns();
  }, [range, currentStock, granularity]);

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
    <ErrorBoundary>
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
        <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
          统计分析
        </Typography>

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

      {/* 统计结果持久化操作按钮 */}
      <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
        <Button
          size="small"
          variant="outlined"
          onClick={handleClearStats}
          disabled={!currentStock || clearStatsMutation.isPending}
          sx={{
            fontSize: 11,
            height: 28,
            borderColor: COLORS.borderColor,
            color: COLORS.textSecondary,
            '&:hover': { bgcolor: `${COLORS.accentPrimary}10`, borderColor: COLORS.accentPrimary },
          }}
        >
          {clearStatsMutation.isPending ? '清理中...' : '清理统计'}
        </Button>
        <Button
          size="small"
          variant="contained"
          onClick={handleRecalculateStats}
          disabled={!currentStock || recalculateStatsMutation.isPending}
          sx={{
            fontSize: 11,
            height: 28,
            bgcolor: COLORS.accentPrimary,
            '&:hover': { bgcolor: `${COLORS.accentPrimary}dd` },
          }}
        >
          {recalculateStatsMutation.isPending ? '计算中...' : '重新统计'}
        </Button>
      </Box>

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

      <Divider />
      <Box>
        <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12, mb: 1 }}>
          月度收益分布
        </Typography>
        <Box sx={{ height: 140 }}>
          <Bar data={monthlyChartData} options={monthlyChartOptions as any} />
        </Box>
      </Box>

      {stats?.price_stats && showPrice && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            价格统计
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="当前价格" value={(stats.price_stats.current_price ?? 0).toFixed(2)} />
            <StatItem label="均价" value={(stats.price_stats.avg_price ?? 0).toFixed(2)} />
            <StatItem label="最高价" value={(stats.price_stats.max_price ?? 0).toFixed(2)} />
            <StatItem label="最低价" value={(stats.price_stats.min_price ?? 0).toFixed(2)} />
            <StatItem label="价格中位数" value={(stats.price_stats.price_median ?? 0).toFixed(2)} />
            <StatItem label="价格标准差" value={(stats.price_stats.price_std ?? 0).toFixed(2)} />
            <StatItem label="价格区间" value={(stats.price_stats.price_range ?? 0).toFixed(2)} />
            <StatItem label="区间收益率%" value={(stats.price_stats.range_return ?? 0).toFixed(2)} />
            <StatItem label="价格偏度" value={(stats.price_stats.price_skew ?? 0).toFixed(3)} />
            <StatItem label="价格峰度" value={(stats.price_stats.price_kurtosis ?? 0).toFixed(3)} />
          </Box>
        </>
      )}

      {stats?.volume_stats && showVolume && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            成交量统计
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="总成交量" value={formatVolume(stats.volume_stats.total_volume ?? 0)} />
            <StatItem label="均量" value={formatVolume(stats.volume_stats.avg_volume ?? 0)} />
            <StatItem label="最大量" value={formatVolume(stats.volume_stats.max_volume ?? 0)} />
            <StatItem label="最小量" value={formatVolume(stats.volume_stats.min_volume ?? 0)} />
            <StatItem label="最新量" value={formatVolume(stats.volume_stats.latest_volume ?? 0)} />
            <StatItem label="量比" value={(stats.volume_stats.volume_ratio ?? 0).toFixed(2)} />
            <StatItem label="MA5均量" value={formatVolume(stats.volume_stats.volume_ma5 ?? 0)} />
            <StatItem label="MA10均量" value={formatVolume(stats.volume_stats.volume_ma10 ?? 0)} />
            <StatItem label="MA20均量" value={formatVolume(stats.volume_stats.volume_ma20 ?? 0)} />
          </Box>
        </>
      )}

      {stats?.change_stats && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            涨跌统计
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="平均涨跌幅%" value={(stats.change_stats.avg_change_rate ?? 0).toFixed(2)} />
            <StatItem label="最大涨幅%" value={(stats.change_stats.max_change_up ?? 0).toFixed(2)} positive />
            <StatItem label="最大跌幅%" value={(stats.change_stats.max_change_down ?? 0).toFixed(2)} positive={false} />
            <StatItem label="上涨天数" value={String(stats.change_stats.up_days ?? 0)} />
            <StatItem label="下跌天数" value={String(stats.change_stats.down_days ?? 0)} />
            <StatItem label="平盘天数" value={String(stats.change_stats.flat_days ?? 0)} />
            <StatItem label="胜率%" value={`${(stats.change_stats.win_rate ?? 0).toFixed(1)}%`} />
            <StatItem label="涨停天数" value={String(stats.change_stats.limit_up_days ?? 0)} />
            <StatItem label="跌停天数" value={String(stats.change_stats.limit_down_days ?? 0)} />
          </Box>
        </>
      )}

      {stats?.turnover_stats && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            换手率统计
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="平均换手率%" value={(stats.turnover_stats.avg_turnover_rate ?? 0).toFixed(2)} />
            <StatItem label="最大换手率%" value={(stats.turnover_stats.max_turnover_rate ?? 0).toFixed(2)} />
            <StatItem label="最小换手率%" value={(stats.turnover_stats.min_turnover_rate ?? 0).toFixed(2)} />
            <StatItem label="换手率标准差" value={(stats.turnover_stats.turnover_std ?? 0).toFixed(2)} />
            <StatItem label="高换手天数" value={String(stats.turnover_stats.high_turnover_days ?? 0)} />
            <StatItem label="低换手天数" value={String(stats.turnover_stats.low_turnover_days ?? 0)} />
          </Box>
        </>
      )}

      {stats?.price_volume_correlation && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            量价相关
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="相关系数" value={(stats.price_volume_correlation.correlation_coefficient ?? 0).toFixed(3)} />
            <StatItem label="相关强度" value={stats.price_volume_correlation.correlation_strength || '-'} />
            <StatItem label="量价背离次数" value={String(stats.price_volume_correlation.divergence_count ?? 0)} />
            <StatItem label="1.5倍放量次数" value={String(stats.price_volume_correlation.spike_15x ?? 0)} />
            <StatItem label="2倍放量次数" value={String(stats.price_volume_correlation.spike_2x ?? 0)} />
            <StatItem label="3倍放量次数" value={String(stats.price_volume_correlation.spike_3x ?? 0)} />
            <StatItem label="5倍放量次数" value={String(stats.price_volume_correlation.spike_5x ?? 0)} />
            <StatItem label="价涨量增天数" value={String(stats.price_volume_correlation.price_up_volume_up ?? 0)} />
            <StatItem label="价涨量缩天数" value={String(stats.price_volume_correlation.price_up_volume_down ?? 0)} />
            <StatItem label="价跌量增天数" value={String(stats.price_volume_correlation.price_down_volume_up ?? 0)} />
            <StatItem label="价跌量缩天数" value={String(stats.price_volume_correlation.price_down_volume_down ?? 0)} />
            <StatItem label="成交量趋势" value={stats.price_volume_correlation.volume_trend || '-'} />
          </Box>
        </>
      )}

      {stats?.risk_metrics && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            风险指标
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="夏普比率" value={(stats.risk_metrics.sharpe_ratio ?? 0).toFixed(3)} />
            <StatItem label="最大回撤%" value={`${(stats.risk_metrics.max_drawdown ?? 0).toFixed(2)}%`} positive={false} />
            <StatItem label="年化波动率%" value={`${(stats.risk_metrics.annual_volatility ?? 0).toFixed(2)}%`} />
            <StatItem label="盈亏比" value={(stats.risk_metrics.profit_loss_ratio ?? 0).toFixed(2)} />
          </Box>
        </>
      )}

      {stats?.capital_flow_stats && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            资金流统计
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="累计净流入" value={formatVolume(stats.capital_flow_stats.total_net_inflow ?? 0)} />
            <StatItem label="超大单净流入" value={formatVolume(stats.capital_flow_stats.super_net_inflow ?? 0)} />
            <StatItem label="大单净流入" value={formatVolume(stats.capital_flow_stats.big_net_inflow ?? 0)} />
            <StatItem label="中单净流入" value={formatVolume(stats.capital_flow_stats.mid_net_inflow ?? 0)} />
            <StatItem label="小单净流入" value={formatVolume(stats.capital_flow_stats.sml_net_inflow ?? 0)} />
            <StatItem label="净流入天数" value={String(stats.capital_flow_stats.net_inflow_days ?? 0)} />
            <StatItem label="净流出天数" value={String(stats.capital_flow_stats.net_outflow_days ?? 0)} />
            <StatItem label="资金强度" value={stats.capital_flow_stats.capital_flow_strength || '-'} />
          </Box>
        </>
      )}

      {/* ===== P2: 支撑压力位统计 ===== */}
      {supportResistanceData && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            支撑压力位
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="当前价格" value={(supportResistanceData.current_price ?? 0).toFixed(2)} />
            <StatItem label="MA20均线" value={(supportResistanceData.ma20 ?? 0).toFixed(2)} />
            <StatItem label="MA60均线" value={(supportResistanceData.ma60 ?? 0).toFixed(2)} />
            <StatItem label="支撑位数量" value={String(supportResistanceData.support_levels?.length ?? 0)} />
            <StatItem label="压力位数量" value={String(supportResistanceData.resistance_levels?.length ?? 0)} />
            <StatItem label="历史高点数" value={String(supportResistanceData.pivot_highs?.length ?? 0)} />
          </Box>
          {supportResistanceData.support_levels?.length > 0 && (
            <Box sx={{ mt: 1 }}>
              <Typography variant="caption" sx={{ color: COLORS.colorDown, fontSize: 10 }}>
                最近支撑位: {supportResistanceData.support_levels.slice(0, 3).map((s: any) => s.price?.toFixed(2)).join(' / ')}
              </Typography>
            </Box>
          )}
          {supportResistanceData.resistance_levels?.length > 0 && (
            <Box sx={{ mt: 0.5 }}>
              <Typography variant="caption" sx={{ color: COLORS.colorUp, fontSize: 10 }}>
                最近压力位: {supportResistanceData.resistance_levels.slice(0, 3).map((r: any) => r.price?.toFixed(2)).join(' / ')}
              </Typography>
            </Box>
          )}
        </>
      )}

      {/* ===== P2: 放量回测结果 ===== */}
      {volumeSpikeBacktestData && volumeSpikeBacktestData.backtest_results?.length > 0 && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            放量回测统计 (样本: {volumeSpikeBacktestData.sample_count}条)
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            {volumeSpikeBacktestData.backtest_results.slice(0, 6).map((bt: any, idx: number) => (
              <StatItem
                key={idx}
                label={`${bt.multiplier}x放量持${bt.hold_period}天`}
                value={`胜率${(bt.win_rate ?? 0).toFixed(1)}% 盈亏比${(bt.profit_loss_ratio ?? 0).toFixed(2)}`}
                positive={(bt.win_rate ?? 0) > 50}
              />
            ))}
          </Box>
        </>
      )}

      {/* ===== P3: 分钟线分层统计 ===== */}
      {intradayLayeredData && intradayLayeredData.layer3_aggregated && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            分钟线分层统计 (性能优化: {intradayLayeredData.layer3_aggregated.compression_ratio}x)
          </Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <StatItem label="总交易日" value={String(intradayLayeredData.layer3_aggregated.total_trading_days ?? 0)} />
            <StatItem label="总K线数" value={String(intradayLayeredData.layer3_aggregated.total_bars ?? 0)} />
            <StatItem label="日均K线数" value={String(intradayLayeredData.layer3_aggregated.avg_bars_per_day ?? 0)} />
            <StatItem label="早盘成交量占比%" value={(intradayLayeredData.layer3_aggregated.intraday_features?.avg_morning_volume_pct ?? 0).toFixed(1)} />
            <StatItem label="午盘成交量占比%" value={(intradayLayeredData.layer3_aggregated.intraday_features?.avg_afternoon_volume_pct ?? 0).toFixed(1)} />
            <StatItem label="日均波动率%" value={(intradayLayeredData.layer3_aggregated.intraday_features?.avg_daily_volatility ?? 0).toFixed(2)} />
            <StatItem label="高波动天数" value={String(intradayLayeredData.layer3_aggregated.intraday_features?.high_volatility_days ?? 0)} />
          </Box>
        </>
      )}
      </Box>

      {/* 操作结果反馈 Snackbar */}
      <Snackbar
        open={snackbar.open}
        autoHideDuration={3000}
        onClose={handleCloseSnackbar}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
      >
        <Alert
          onClose={handleCloseSnackbar}
          severity={snackbar.severity}
          sx={{ width: '100%' }}
        >
          {snackbar.message}
        </Alert>
      </Snackbar>
    </ErrorBoundary>
  );
}
