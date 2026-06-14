/**
 * ⚠️ DEPRECATED - 旧统计分析面板（基于 stats_algorithms.py）
 *
 * 此组件已废弃，仅保留用于回退。新版面板请使用 FactorStatsPanel。
 *
 * 废弃原因（对齐 因子系统-项目落地实操指南 §6.6.1）：
 * - 数据源走 stats_algorithms.py（被标记为废弃，见 §2.5）
 * - 与因子系统架构脱节：重复计算已缓存的因子值
 * - 与 FactorSummaryPanel 职责重叠
 *
 * 替代方案：
 * - 路径：@/features/stats/components/FactorStatsPanel
 * - 数据源：factor_value / event_evaluation / event_log 表
 * - 路由：features/stats → FactorStatsPanel
 * - 已废弃时间：2026-06-14
 *
 * StatsPanel - 统计分析面板（P0-P3完整展示）
 *
 * 架构：
 * - P0: 价格/成交量/涨跌/换手率 基础统计卡片
 * - P1: 量价相关详情 + 资金流统计 + 风险指标
 * - P2: 支撑压力位表格 + 放量回测表格
 * - P3: 分钟线分层统计（仅分钟线粒度显示）
 * - 图表：累计收益率 + 月度收益分布（基于真实K线数据计算，非mock）
 */
import { useState, useMemo, useEffect, useRef, useCallback } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Divider from '@mui/material/Divider';
import Chip from '@mui/material/Chip';
import Button from '@mui/material/Button';
import Alert from '@mui/material/Alert';
import CircularProgress from '@mui/material/CircularProgress';
import Snackbar from '@mui/material/Snackbar';
import Table from '@mui/material/Table';
import TableBody from '@mui/material/TableBody';
import TableCell from '@mui/material/TableCell';
import TableContainer from '@mui/material/TableContainer';
import TableHead from '@mui/material/TableHead';
import TableRow from '@mui/material/TableRow';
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
import { useStatsOverlayStore, computePriceLevels, computeVolumeSpikeMarkers, computeMALines } from '@/stores/useStatsOverlayStore';
import { klineService } from '@/services/klineService';
import {
  useStockStats,
  useSupportResistanceStats,
  useVolumeSpikeBacktest,
  useIntradayLayeredStats,
  useClearStats,
  useRecalculateStats,
} from '../hooks/useStats';
import {
  computeCumulativeReturns,
  computeMonthlyReturns,
} from '@/utils/statsCalculations';
import GranularitySelector from './GranularitySelector';
import ErrorBoundary from '@/components/common/ErrorBoundary';
import TaskProgressBar from '@/components/common/TaskProgressBar';
import { formatVolume, StatItemRow, formatPrice } from '@/components/common';
import type { GranularityType, TimeRangePreset } from '@/types/common';
import type { KLineDataPoint } from '@/types/kline';

// ── Chart.js 注册 ──
ChartJS.register(
  CategoryScale, LinearScale, PointElement, LineElement,
  BarElement, Filler, Title, Tooltip, Legend,
);

// ── 自定义Chart.js插件：柱形图数值标签 ──
/**
 * 在柱形图每个柱子顶部显示具体数值
 * 使用afterDraw钩子在canvas上直接绘制文本
 */
const barDataLabelsPlugin = {
  id: 'barDataLabels',
  afterDraw(chart: ChartJS) {
    const ctx = chart.ctx;
    ctx.save();

    chart.data.datasets.forEach((dataset, i) => {
      if (chart.getDatasetMeta(i).hidden) return;

      // 检查是否为柱状图数据集
      const meta = chart.getDatasetMeta(i);
      // 通过检查是否有bar属性或数据特征来判断
      const isBarChart = meta.data.length > 0 && 'width' in meta.data[0];
      if (!isBarChart) return; // 非柱状图跳过

      meta.data.forEach((bar: any, index: number) => {
        const rawValue = dataset.data[index];
        if (rawValue === null || rawValue === undefined) return;

        // 确保value是数字类型
        const value = typeof rawValue === 'number' ? rawValue : Array.isArray(rawValue) ? rawValue[0] : 0;

        // 绘制数值标签
        const label = `${value.toFixed(1)}%`;
        const x = bar.x;
        const y = bar.y - (value >= 0 ? -8 : 12); // 正值在上方，负值在下方

        ctx.fillStyle = value >= 0 ? COLORS.colorDown : COLORS.colorUp;
        ctx.font = "bold 9px 'JetBrains Mono', monospace";
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(label, x, y);
      });
    });

    ctx.restore();
  },
};

// 注册自定义插件
ChartJS.register(barDataLabelsPlugin);

// ── 统计模式切换 ──
type StatsMode = 'combined' | 'volume' | 'price' | 'advanced' | 'backtest';
const STATS_MODES: { value: StatsMode; label: string }[] = [
  { value: 'combined', label: '综合' },
  { value: 'price', label: '价统计' },
  { value: 'volume', label: '量统计' },
  { value: 'advanced', label: '进阶' },
  { value: 'backtest', label: '回测' },
];

const TIME_PERIODS: { value: TimeRangePreset; label: string }[] = [
  { value: '30d', label: '近30天' },
  { value: '90d', label: '近90天' },
  { value: '1y', label: '近1年' },
  { value: '3y', label: '全部' },
];

/** 格式化金额（万/亿） */
function formatAmount(val: number): string {
  if (Math.abs(val) >= 1e8) return `${(val / 1e8).toFixed(2)}亿`;
  if (Math.abs(val) >= 1e4) return `${(val / 1e4).toFixed(2)}万`;
  return val.toFixed(0);
}

export default function StatsPanel() {
  const currentStock = useStockStore((s) => s.currentStock);
  const [granularity, setGranularity] = useState<GranularityType>('K_DAY');
  const [range, setRange] = useState<TimeRangePreset>('90d');
  const [statsMode, setStatsMode] = useState<StatsMode>('combined');

  // Snackbar
  const [snackbar, setSnackbar] = useState<{
    open: boolean;
    message: string;
    severity: 'success' | 'error' | 'info';
  }>({ open: false, message: '', severity: 'info' });

  // ── 图表联动状态（十字光标 + 数值显示）──
  /** 联动索引：-1表示无hover */
  const [crosshairIndex, setCrosshairIndex] = useState<number>(-1);
  /** 十字光标数值（累计收益曲线） */
  const [lineCrosshairValue, setLineCrosshairValue] = useState<{ x: string; y: number } | null>(null);
  /** 十字光标数值（月度柱状图） */
  const [barCrosshairValue, setBarCrosshairValue] = useState<{ x: string; y: number } | null>(null);

  /** 图表实例refs */
  const lineChartRef = useRef<ChartJS<'line'>>(null);
  const barChartRef = useRef<ChartJS<'bar'>>(null);

  // ── 数据获取 ──

  // P0+P1: 基础+进阶统计
  const { data: stats, isLoading, error } = useStockStats(currentStock, { granularity, range });

  // P2: 支撑压力位
  const { data: srData } = useSupportResistanceStats(currentStock, { granularity, range });

  // P2: 放量回测
  const { data: btData } = useVolumeSpikeBacktest(currentStock, { granularity, range });

  // P3: 分钟线分层（仅对分钟线有效）
  const isIntraday = ['K_1M', 'K_5M', 'K_30M', 'K_60M'].includes(granularity);
  const { data: intraData } = useIntradayLayeredStats(
    currentStock,
    { granularity: 'K_1M', range },
  );

  // K线原始数据（用于图表计算——累计收益、月度收益基于真实close价格）
  const [klines, setKlines] = useState<KLineDataPoint[]>([]);
  useEffect(() => {
    if (!currentStock) { setKlines([]); return; }
    let cancelled = false;
    klineService.getKLine(currentStock, {
      type: granularity as unknown as import('@/types/common').KLinePeriod,
      ...(range === '30d' ? { start: daysAgo(30) } :
        range === '90d' ? { start: daysAgo(90) } :
        range === '1y' ? { start: daysAgo(365) } : {}),
    }).then((data) => {
      if (!cancelled) setKlines(data || []);
    });
    return () => { cancelled = true; };
  }, [currentStock, granularity, range]);

  // ── 统计叠加层数据计算（存入store，供K线图使用）──
  const setOverlayData = useStatsOverlayStore((s) => s.setOverlayData);
  useEffect(() => {
    if (!currentStock || !klines || klines.length === 0) return;

    // 计算支撑压力位
    const { support, resistance } = computePriceLevels(srData);

    // 计算放量信号（>=2倍均量才显示，避免过于密集）
    const volumeSpikeMarkers = computeVolumeSpikeMarkers(klines, 2.0);

    // 计算均线（MA5/MA10/MA20/MA60）
    const maLines = computeMALines(klines);

    // 存入store
    setOverlayData({
      code: currentStock,
      granularity,
      range,
      supportLevels: support,
      resistanceLevels: resistance,
      volumeSpikeMarkers,
      capitalFlowMarkers: [], // TODO: 资金流需要时间序列数据，后续实现
      maLines,
    });
  }, [currentStock, klines, srData, granularity, range, setOverlayData]);

  // 持久化操作
  const clearMutation = useClearStats();
  const recalcMutation = useRecalculateStats();

  // ── 图表数据（真实计算，非mock）──
  const cumulativeData = useMemo(
    () => computeCumulativeReturns(klines),
    [klines],
  );
  const monthlyData = useMemo(
    () => computeMonthlyReturns(klines),
    [klines],
  );

  /**
   * 处理图表hover事件，实现联动
   * 当一个图表hover时，另一个图表也同步到相同索引
   */
  const handleLineHover = useCallback((elements: any[]) => {
    if (elements.length > 0) {
      const idx = elements[0].index;
      setCrosshairIndex(idx);
      if (cumulativeData.values[idx] !== undefined) {
        setLineCrosshairValue({
          x: cumulativeData.labels[idx],
          y: cumulativeData.values[idx],
        });
        // 同步柱状图
        if (monthlyData.values[idx] !== undefined) {
          setBarCrosshairValue({
            x: monthlyData.labels[idx],
            y: monthlyData.values[idx],
          });
        }
      }
    } else {
      setCrosshairIndex(-1);
      setLineCrosshairValue(null);
      setBarCrosshairValue(null);
    }
  }, [cumulativeData, monthlyData]);

  const handleBarHover = useCallback((elements: any[]) => {
    if (elements.length > 0) {
      const idx = elements[0].index;
      setCrosshairIndex(idx);
      if (monthlyData.values[idx] !== undefined) {
        setBarCrosshairValue({
          x: monthlyData.labels[idx],
          y: monthlyData.values[idx],
        });
        // 同步折线图
        if (cumulativeData.values[idx] !== undefined) {
          setLineCrosshairValue({
            x: cumulativeData.labels[idx],
            y: cumulativeData.values[idx],
          });
        }
      }
    } else {
      setCrosshairIndex(-1);
      setLineCrosshairValue(null);
      setBarCrosshairValue(null);
    }
  }, [cumulativeData, monthlyData]);

  const cumulativeChartData = useMemo(() => {
    const vals = cumulativeData.values;
    const lastVal = vals[vals.length - 1] ?? 0;
    const mainColor = lastVal >= 0 ? COLORS.colorDown : COLORS.colorUp;
    const { start, end } = cumulativeData.maxDrawdown;
    return {
      labels: cumulativeData.labels,
      datasets: [
        {
          label: '累计收益 (%)',
          data: vals,
          borderColor: mainColor,
          backgroundColor: `${mainColor}22`,
          fill: true,
          tension: 0.3,
          pointRadius: 0,
          borderWidth: 1.5,
        },
        {
          label: '最大回撤区域',
          data: vals.map((v, i) => (i >= start && i <= end ? v : null)),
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

  const monthlyChartData = useMemo(() => ({
    labels: monthlyData.labels,
    datasets: [{
      label: '月度收益 (%)',
      data: monthlyData.values,
      backgroundColor: monthlyData.values.map((v) =>
        v >= 0 ? `${COLORS.colorDown}88` : `${COLORS.colorUp}88`),
      borderColor: monthlyData.values.map((v) =>
        v >= 0 ? COLORS.colorDown : COLORS.colorUp),
      borderWidth: 0.5,
      borderRadius: 2,
    }],
  }), [monthlyData]);

  // ── 显示控制 ──
  const showPrice = statsMode === 'combined' || statsMode === 'price';
  const showVolume = statsMode === 'combined' || statsMode === 'volume';
  const showAdvanced = statsMode === 'combined' || statsMode === 'advanced';
  const showBacktest = statsMode === 'combined' || statsMode === 'backtest';

  const ps = stats?.price_stats;
  const vs = stats?.volume_stats;
  const cs = stats?.change_stats;
  const ts = stats?.turnover_stats;
  const pvc = stats?.price_volume_correlation;
  const cfs = stats?.capital_flow_stats;
  const rm = stats?.risk_metrics;

  // ── 操作处理 ──
  const handleClear = async () => {
    if (!currentStock) return;
    try {
      const r = await clearMutation.mutateAsync(currentStock);
      setSnackbar({ open: true, message: r.message || '清理成功', severity: 'success' });
    } catch { setSnackbar({ open: true, message: '清理失败', severity: 'error' }); }
  };
  const handleRecalc = async () => {
    if (!currentStock) return;
    try {
      const r = await recalcMutation.mutateAsync({ code: currentStock, params: { kline_type: granularity } });
      setSnackbar({ open: true, message: r.message || '重算完成', severity: 'success' });
    } catch { setSnackbar({ open: true, message: '重算失败', severity: 'error' }); }
  };

  // ── 叠加层控制（从store读取状态）──
  const overlayData = useStatsOverlayStore((s) => s.overlayData);
  const toggleSupportResistance = useStatsOverlayStore((s) => s.toggleSupportResistance);
  const toggleVolumeSpikes = useStatsOverlayStore((s) => s.toggleVolumeSpikes);
  const toggleMALines = useStatsOverlayStore((s) => s.toggleMALines);

  /** K线图叠加层控制选项 */
  const OVERLAY_CONTROLS = [
    { key: 'sr', label: '支撑压力', active: overlayData.showSupportResistance, onToggle: toggleSupportResistance, color: COLORS.accentPrimary },
    { key: 'vs', label: '放量信号', active: overlayData.showVolumeSpikes, onToggle: toggleVolumeSpikes, color: COLORS.colorUp },
    { key: 'ma', label: '均线', active: overlayData.showMALines, onToggle: toggleMALines, color: COLORS.accentSecondary },
  ] as const;

  return (
    <ErrorBoundary>
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
        {/* 标题 */}
        <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>统计分析</Typography>

        {/* 模式切换 */}
        <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
          {STATS_MODES.map((m) => (
            <Chip key={m.value} label={m.label} size="small"
              variant={statsMode === m.value ? 'filled' : 'outlined'}
              onClick={() => setStatsMode(m.value)}
              sx={{
                fontSize: 11, height: 26,
                bgcolor: statsMode === m.value ? `${COLORS.accentPrimary}30` : 'transparent',
                color: statsMode === m.value ? COLORS.accentPrimary : COLORS.textSecondary,
                borderColor: COLORS.borderColor,
              }}
            />
          ))}
        </Box>

        {/* 时间范围 */}
        <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
          {TIME_PERIODS.map((tp) => (
            <Chip key={tp.value} label={tp.label} size="small"
              variant={range === tp.value ? 'filled' : 'outlined'}
              onClick={() => setRange(tp.value)}
              sx={{
                fontSize: 11, height: 26,
                bgcolor: range === tp.value ? `${COLORS.accentSecondary}30` : 'transparent',
                color: range === tp.value ? COLORS.accentSecondary : COLORS.textSecondary,
                borderColor: COLORS.borderColor,
              }}
            />
          ))}
        </Box>

        {/* 粒度选择器 */}
        <GranularitySelector
          granularity={granularity}
          onGranularityChange={setGranularity}
          range={range}
          onRangeChange={setRange}
        />

        {/* 操作按钮 + 统一进度条 */}
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
          <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
            <Button size="small" variant="outlined" onClick={handleClear}
              disabled={!currentStock || clearMutation.isPending}
              sx={{ fontSize: 11, height: 28, borderColor: COLORS.borderColor, color: COLORS.textSecondary,
                '&:hover': { bgcolor: `${COLORS.accentPrimary}10`, borderColor: COLORS.accentPrimary } }}>
              {clearMutation.isPending ? '清理中...' : '清理统计'}
            </Button>
            <Button size="small" variant="contained" onClick={handleRecalc}
              disabled={!currentStock || recalcMutation.isPending}
              sx={{ fontSize: 11, height: 28, bgcolor: COLORS.accentPrimary,
                '&:hover': { bgcolor: `${COLORS.accentPrimary}dd` } }}>
              {recalcMutation.isPending ? '计算中...' : '重新统计'}
            </Button>
          </Box>

          {/* 统一进度条（支持多任务并列） */}
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
            {/* 清理统计进度 */}
            <TaskProgressBar
              taskId="stats_clear"
              value={clearMutation.isPending ? undefined : 100}
              message={clearMutation.isPending ? '正在清理统计数据...' : ''}
              visible={clearMutation.isPending}
              height={3}
              showPercent={false}
              autoHide={true}
            />
            {/* 重新统计进度 */}
            <TaskProgressBar
              taskId="stats_recalc"
              value={recalcMutation.isPending ? undefined : 100}
              message={recalcMutation.isPending ? `正在重新计算${granularity}粒度统计...` : ''}
              visible={recalcMutation.isPending}
              height={3}
              showPercent={false}
              autoHide={true}
            />
          </Box>
        </Box>

        {/* K线图叠加层控制 */}
        {klines.length > 0 && (
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
            <Typography sx={{ color: COLORS.textSecondary, fontSize: 11 }}>K线图叠加层</Typography>
            <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
              {OVERLAY_CONTROLS.map((ctrl) => (
                <Chip key={ctrl.key} label={ctrl.label} size="small"
                  variant={ctrl.active ? 'filled' : 'outlined'}
                  onClick={ctrl.onToggle}
                  sx={{
                    fontSize: 11, height: 26,
                    bgcolor: ctrl.active ? `${ctrl.color}30` : 'transparent',
                    color: ctrl.active ? ctrl.color : COLORS.textSecondary,
                    borderColor: ctrl.active ? ctrl.color : COLORS.borderColor,
                  }}
                />
              ))}
            </Box>
            <Typography sx={{ color: COLORS.textMuted, fontSize: 10 }}>
              切换后K线图将自动更新显示
            </Typography>
          </Box>
        )}

        {/* 加载状态 */}
        {isLoading && (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 3 }}>
            <CircularProgress size={24} />
          </Box>
        )}
        {error && (
          <Typography sx={{ color: COLORS.colorUp, fontSize: 12, textAlign: 'center' }}>
            加载失败: {(error as Error)?.message}
          </Typography>
        )}
        {!currentStock && !isLoading && (
          <Typography sx={{ color: COLORS.textMuted, textAlign: 'center', py: 2 }}>
            请先选择股票
          </Typography>
        )}

        {/* ═══════════════ 图表区 ═══════════════ */}
        {klines.length > 0 && (
          <>
            <Divider />
            {/* 累计收益率曲线 + 十字光标数值显示 */}
            <Box sx={{ position: 'relative' }}>
              <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 1 }}>
                <Typography sx={{ color: COLORS.textSecondary, fontSize: 12 }}>累计收益率曲线</Typography>
                <Box sx={{ display: 'flex', gap: 1, alignItems: 'center' }}>
                  {lineCrosshairValue && (
                    <Box sx={{
                      px: 1, py: 0.25,
                      bgcolor: `${COLORS.accentPrimary}20`,
                      borderRadius: 0.5,
                      border: `1px solid ${COLORS.accentPrimary}40`,
                    }}>
                      <Typography sx={{ fontSize: 10, color: COLORS.textSecondary, fontFamily: "'JetBrains Mono', monospace" }}>
                        {lineCrosshairValue.x}: <span style={{ color: lineCrosshairValue.y >= 0 ? COLORS.colorDown : COLORS.colorUp, fontWeight: 600 }}>{lineCrosshairValue.y.toFixed(2)}%</span>
                      </Typography>
                    </Box>
                  )}
                  <Typography sx={{ color: COLORS.colorUp, fontSize: 10 }}>
                    最大回撤: {cumulativeData.maxDrawdown.value}%
                  </Typography>
                </Box>
              </Box>
              <Box sx={{ height: 150 }}>
                <Line
                  ref={lineChartRef}
                  data={cumulativeChartData}
                  options={chartOptions('累计收益 (%)', crosshairIndex)}
                  onMouseMove={(event: React.MouseEvent<HTMLCanvasElement>) => {
                    const chart = lineChartRef.current;
                    if (!chart || !event.nativeEvent) return;
                    const nativeEvent = event.nativeEvent as MouseEvent;
                    const rect = chart.canvas.getBoundingClientRect();
                    const x = nativeEvent.clientX - rect.left;
                    // 使用position参数获取元素
                    const elements = chart.getElementsAtEventForMode(
                      { x, y: 0 } as unknown as Event,
                      'index',
                      { intersect: false },
                      false,
                    );
                    handleLineHover(elements);
                  }}
                  onMouseLeave={() => {
                    setCrosshairIndex(-1);
                    setLineCrosshairValue(null);
                    setBarCrosshairValue(null);
                  }}
                />
              </Box>
            </Box>

            <Divider />
            {/* 月度收益分布 + 数值标签 */}
            <Box sx={{ position: 'relative' }}>
              <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 1 }}>
                <Typography sx={{ color: COLORS.textSecondary, fontSize: 12 }}>月度收益分布</Typography>
                {barCrosshairValue && (
                  <Box sx={{
                    px: 1, py: 0.25,
                    bgcolor: `${COLORS.accentSecondary}20`,
                    borderRadius: 0.5,
                    border: `1px solid ${COLORS.accentSecondary}40`,
                  }}>
                    <Typography sx={{ fontSize: 10, color: COLORS.textSecondary, fontFamily: "'JetBrains Mono', monospace" }}>
                      {barCrosshairValue.x}: <span style={{ color: barCrosshairValue.y >= 0 ? COLORS.colorDown : COLORS.colorUp, fontWeight: 600 }}>{barCrosshairValue.y.toFixed(2)}%</span>
                    </Typography>
                  </Box>
                )}
              </Box>
              <Box sx={{ height: 140 }}>
                <Bar
                  ref={barChartRef}
                  data={monthlyChartData}
                  options={monthOptions(crosshairIndex)}
                  onMouseMove={(event: React.MouseEvent<HTMLCanvasElement>) => {
                    const chart = barChartRef.current;
                    if (!chart || !event.nativeEvent) return;
                    const nativeEvent = event.nativeEvent as MouseEvent;
                    const rect = chart.canvas.getBoundingClientRect();
                    const x = nativeEvent.clientX - rect.left;
                    // 使用position参数获取元素
                    const elements = chart.getElementsAtEventForMode(
                      { x, y: 0 } as unknown as Event,
                      'index',
                      { intersect: false },
                      false,
                    );
                    handleBarHover(elements);
                  }}
                  onMouseLeave={() => {
                    setCrosshairIndex(-1);
                    setLineCrosshairValue(null);
                    setBarCrosshairValue(null);
                  }}
                />
              </Box>
            </Box>
          </>
        )}

        {/* ═══════════════ P0: 价格统计 ═══════════════ */}
        {ps && showPrice && (
          <>
            <Divider />
            <SectionTitle>价格统计</SectionTitle>
            <StatGrid>
              <StatItemRow label="当前价" value={ps.current_price.toFixed(2)} />
              <StatItemRow label="均价" value={ps.avg_price.toFixed(2)} />
              <StatItemRow label="最高价" value={ps.max_price.toFixed(2)} />
              <StatItemRow label="最低价" value={ps.min_price.toFixed(2)} />
              <StatItemRow label="中位数" value={ps.price_median.toFixed(2)} />
              <StatItemRow label="标准差" value={ps.price_std.toFixed(2)} />
              <StatItemRow label="价格区间" value={ps.price_range.toFixed(2)} />
              <StatItemRow label="区间收益%" value={ps.range_return.toFixed(2)} />
              <StatItemRow label="偏度" value={ps.price_skew.toFixed(3)} />
              <StatItemRow label="峰度" value={ps.price_kurtosis.toFixed(3)} />
            </StatGrid>
          </>
        )}

        {/* ═══════════════ P0: 成交量统计 ═══════════════ */}
        {vs && showVolume && (
          <>
            <Divider />
            <SectionTitle>成交量统计</SectionTitle>
            <StatGrid>
              <StatItemRow label="总成交量" value={formatVolume(vs.total_volume)} />
              <StatItemRow label="均量" value={formatVolume(vs.avg_volume)} />
              <StatItemRow label="最大量" value={formatVolume(vs.max_volume)} />
              <StatItemRow label="最小量" value={formatVolume(vs.min_volume)} />
              <StatItemRow label="最新量" value={formatVolume(vs.latest_volume)} />
              <StatItemRow label="量比" value={vs.volume_ratio.toFixed(2)} />
              <StatItemRow label="MA5均量" value={formatVolume(vs.volume_ma5)} />
              <StatItemRow label="MA10均量" value={formatVolume(vs.volume_ma10)} />
              <StatItemRow label="MA20均量" value={formatVolume(vs.volume_ma20)} />
            </StatGrid>
          </>
        )}

        {/* ═══════════════ P0: 涨跌统计 ═══════════════ */}
        {cs && showPrice && (
          <>
            <Divider />
            <SectionTitle>涨跌统计</SectionTitle>
            <StatGrid>
              <StatItemRow label="平均涨跌幅%" value={cs.avg_change_rate.toFixed(2)} />
              <StatItemRow label="最大涨幅%" value={cs.max_change_up.toFixed(2)} positive />
              <StatItemRow label="最大跌幅%" value={cs.max_change_down.toFixed(2)} positive={false} />
              <StatItemRow label="上涨天数" value={String(cs.up_days)} />
              <StatItemRow label="下跌天数" value={String(cs.down_days)} />
              <StatItemRow label="平盘天数" value={String(cs.flat_days)} />
              <StatItemRow label="胜率%" value={`${cs.win_rate.toFixed(1)}%`} />
              <StatItemRow label="涨停次数" value={String(cs.limit_up_days)} />
              <StatItemRow label="跌停次数" value={String(cs.limit_down_days)} />
            </StatGrid>
          </>
        )}

        {/* ═══════════════ P0: 换手率统计 ═══════════════ */}
        {ts && showVolume && (
          <>
            <Divider />
            <SectionTitle>换手率统计</SectionTitle>
            <StatGrid>
              <StatItemRow label="平均换手率%" value={ts.avg_turnover_rate.toFixed(2)} />
              <StatItemRow label="最大换手率%" value={ts.max_turnover_rate.toFixed(2)} />
              <StatItemRow label="最小换手率%" value={ts.min_turnover_rate.toFixed(2)} />
              <StatItemRow label="标准差" value={ts.turnover_std.toFixed(2)} />
              <StatItemRow label="高换手天数" value={String(ts.high_turnover_days)} />
              <StatItemRow label="低换手天数" value={String(ts.low_turnover_days)} />
            </StatGrid>
          </>
        )}

        {/* ═══════════════ P1: 量价关系统计（完整12项）═══════════════ */}
        {pvc && showAdvanced && (
          <>
            <Divider />
            <SectionTitle>量价关系统计</SectionTitle>
            <StatGrid>
              <StatItemRow label="相关系数" value={pvc.correlation_coefficient.toFixed(3)} />
              <StatItemRow label="相关强度" value={pvc.correlation_strength || '-'} />
              <StatItemRow label="量价背离次数" value={String(pvc.divergence_count ?? 0)}
                positive={false} />
              <StatItemRow label="量能趋势" value={pvc.volume_trend || '-'} />
              <StatItemRow label="1.5倍放量" value={String(pvc.spike_15x ?? 0)} />
              <StatItemRow label="2倍放量" value={String(pvc.spike_2x ?? 0)} />
              <StatItemRow label="3倍放量" value={String(pvc.spike_3x ?? 0)} />
              <StatItemRow label="5倍放量" value={String(pvc.spike_5x ?? 0)} />
              <StatItemRow label="价涨量增天" value={String(pvc.price_up_volume_up ?? 0)} positive />
              <StatItemRow label="价涨量缩天" value={String(pvc.price_up_volume_down ?? 0)} positive={false} />
              <StatItemRow label="价跌量增天" value={String(pvc.price_down_volume_up ?? 0)} positive={false} />
              <StatItemRow label="价跌量缩天" value={String(pvc.price_down_volume_down ?? 0)} />
            </StatGrid>
          </>
        )}

        {/* ═══════════════ P1: 资金流统计 ═══════════════ */}
        {cfs && showAdvanced && (
          <>
            <Divider />
            <SectionTitle>资金流统计</SectionTitle>
            <StatGrid>
              <StatItemRow label="总净流入" value={formatAmount(cfs.total_net_inflow)}
                positive={cfs.total_net_inflow > 0} />
              <StatItemRow label="主力净流入" value={formatAmount(
                (cfs.super_net_inflow ?? 0) + (cfs.big_net_inflow ?? 0))}
                positive={(cfs.super_net_inflow ?? 0) + (cfs.big_net_inflow ?? 0) > 0} />
              <StatItemRow label="超大单净流入" value={formatAmount(cfs.super_net_inflow ?? 0)}
                positive={cfs.super_net_inflow > 0} />
              <StatItemRow label="大单净流入" value={formatAmount(cfs.big_net_inflow ?? 0)}
                positive={cfs.big_net_inflow > 0} />
              <StatItemRow label="中单净流入" value={formatAmount(cfs.mid_net_inflow ?? 0)}
                positive={cfs.mid_net_inflow > 0} />
              <StatItemRow label="小单净流入" value={formatAmount(cfs.sml_net_inflow ?? 0)}
                positive={cfs.sml_net_inflow > 0} />
              <StatItemRow label="净流入天数" value={`${cfs.net_inflow_days ?? 0}天`} />
              <StatItemRow label="资金强度" value={cfs.capital_flow_strength || '-'} />
            </StatGrid>
          </>
        )}

        {/* ═══════════════ P1: 风险指标 ═══════════════ */}
        {rm && showAdvanced && (
          <>
            <Divider />
            <SectionTitle>风险指标</SectionTitle>
            <StatGrid>
              <StatItemRow label="夏普比率" value={rm.sharpe_ratio.toFixed(3)}
                positive={rm.sharpe_ratio > 0} />
              <StatItemRow label="最大回撤%" value={rm.max_drawdown.toFixed(2)} positive={false} />
              <StatItemRow label="年化波动率%" value={rm.annual_volatility.toFixed(2)} />
              <StatItemRow label="盈亏比" value={rm.profit_loss_ratio.toFixed(2)}
                positive={rm.profit_loss_ratio > 1} />
            </StatGrid>
          </>
        )}

        {/* ═══════════════ P2: 支撑压力位 ═══════════════ */}
        {srData && showBacktest && (
          <>
            <Divider />
            <SectionTitle>支撑压力位</SectionTitle>
            {/* 压力位 */}
            <Typography sx={{ color: COLORS.colorUp, fontSize: 11, mt: 0.5 }}>
              压力位（{srData.resistance_levels?.length ?? 0}个）
            </Typography>
            <TableContainer sx={{ maxHeight: 160, '& .MuiTableCell-root': { px: 1, py: 0.5, fontSize: 11 } }}>
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>价位</TableCell><TableCell>成交量密集度</TableCell><TableCell>出现次数</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {(srData.resistance_levels || []).map((level, i) => (
                    <TableRow key={`r-${i}`}>
                      <TableCell sx={{ color: COLORS.colorUp, fontWeight: 500 }}>
                        {level.price.toFixed(2)}
                      </TableCell>
                      <TableCell>{formatVolume(level.volume)}</TableCell>
                      <TableCell>{level.count}</TableCell>
                    </TableRow>
                  ))}
                  {(!srData.resistance_levels || srData.resistance_levels.length === 0) && (
                    <TableRow><TableCell colSpan={3} sx={{ color: COLORS.textMuted, textAlign: 'center' }}>暂无数据</TableCell></TableRow>
                  )}
                </TableBody>
              </Table>
            </TableContainer>

            {/* 支撑位 */}
            <Typography sx={{ color: COLORS.colorDown, fontSize: 11, mt: 1 }}>
              支撑位（{srData.support_levels?.length ?? 0}个）
            </Typography>
            <TableContainer sx={{ maxHeight: 160, '& .MuiTableCell-root': { px: 1, py: 0.5, fontSize: 11 } }}>
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>价位</TableCell><TableCell>成交量密集度</TableCell><TableCell>出现次数</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {(srData.support_levels || []).map((level, i) => (
                    <TableRow key={`s-${i}`}>
                      <TableCell sx={{ color: COLORS.colorDown, fontWeight: 500 }}>
                        {level.price.toFixed(2)}
                      </TableCell>
                      <TableCell>{formatVolume(level.volume)}</TableCell>
                      <TableCell>{level.count}</TableCell>
                    </TableRow>
                  ))}
                  {(!srData.support_levels || srData.support_levels.length === 0) && (
                    <TableRow><TableCell colSpan={3} sx={{ color: COLORS.textMuted, textAlign: 'center' }}>暂无数据</TableCell></TableRow>
                  )}
                </TableBody>
              </Table>
            </TableContainer>

            {/* 均线撑压 */}
            <StatGrid sx={{ mt: 1 }}>
              <StatItemRow label="MA20" value={srData.ma20 ? srData.ma20.toFixed(2) : '-'} />
              <StatItemRow label="MA60" value={srData.ma60 ? srData.ma60.toFixed(2) : '-'} />
              <StatItemRow label="区间最高" value={srData.price_range?.max?.toFixed(2) ?? '-'} />
              <StatItemRow label="区间最低" value={srData.price_range?.min?.toFixed(2) ?? '-'} />
            </StatGrid>
          </>
        )}

        {/* ═══════════════ P2: 放量回测结果表 ═══════════════ */}
        {btData?.backtest_results && btData.backtest_results.length > 0 && showBacktest && (
          <>
            <Divider />
            <SectionTitle>放量回测结果（共{btData.sample_count ?? 0}个信号）</SectionTitle>
            <TableContainer sx={{ maxHeight: 280, '& .MuiTableCell-root': { px: 1, py: 0.5, fontSize: 11 } }}>
              <Table size="small" stickyHeader>
                <TableHead>
                  <TableRow>
                    <TableCell>放量倍数</TableCell>
                    <TableCell>持有周期</TableCell>
                    <TableCell align="right">样本数</TableCell>
                    <TableCell align="right">胜率</TableCell>
                    <TableCell align="right">平均收益</TableCell>
                    <TableCell align="right">最大收益</TableCell>
                    <TableCell align="right">最小收益</TableCell>
                    <TableCell align="right">盈亏比</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {btData.backtest_results.map((row, i) => (
                    <TableRow key={`${row.multiplier}-${row.hold_period}`}>
                      <TableCell>{row.multiplier}倍</TableCell>
                      <TableCell>{row.hold_period}根</TableCell>
                      <TableCell align="right">{row.sample_count}</TableCell>
                      <TableCell align="right"
                        sx={{ color: row.win_rate >= 50 ? COLORS.colorDown : COLORS.colorUp, fontWeight: 600 }}>
                        {row.win_rate.toFixed(1)}%
                      </TableCell>
                      <TableCell align="right"
                        sx={{ color: row.avg_return >= 0 ? COLORS.colorDown : COLORS.colorUp }}>
                        {row.avg_return >= 0 ? '+' : ''}{row.avg_return.toFixed(2)}%
                      </TableCell>
                      <TableCell align="right" sx={{ color: COLORS.colorDown }}>
                        +{row.max_return.toFixed(2)}%
                      </TableCell>
                      <TableCell align="right" sx={{ color: COLORS.colorUp }}>
                        {row.min_return.toFixed(2)}%
                      </TableCell>
                      <TableCell align="right">{row.profit_loss_ratio.toFixed(2)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          </>
        )}

        {/* ═══════════════ P3: 分钟线分层统计 ═══════════════ */}
        {intraData?.layer3_aggregated && isIntraday && showAdvanced && (
          <>
            <Divider />
            <SectionTitle>分钟线分层统计</SectionTitle>
            <Typography sx={{ color: COLORS.textMuted, fontSize: 10, mb: 0.5 }}>
              L3全量聚合 · {intraData.layer3_aggregated.total_bars}根 → {intraData.layer3_aggregated.total_trading_days}日
            </Typography>
            <StatGrid>
              <StatItemRow label="交易日数" value={String(intraData.layer3_aggregated.total_trading_days)} />
              <StatItemRow label="总K线数" value={String(intraData.layer3_aggregated.total_bars)} />
              <StatItemRow label="压缩比" value={intraData.layer3_aggregated.compression_ratio || '-'} />
              <StatItemRow label="日均K线数" value={String(intraData.layer3_aggregated.avg_bars_per_day ?? 0)} />
            </StatGrid>
            {intraData.layer3_aggregated.intraday_features && (
              <StatGrid>
                <StatItemRow label="早盘量能占比%"
                  value={`${intraData.layer3_aggregated.intraday_features.avg_morning_volume_pct?.toFixed(1) ?? '-'}%`} />
                <StatItemRow label="午盘量能占比%"
                  value={`${intraData.layer3_aggregated.intraday_features.avg_afternoon_volume_pct?.toFixed(1) ?? '-'}%`} />
                <StatItemRow label="日均波动率%"
                  value={`${intraData.layer3_aggregated.intraday_features.avg_daily_volatility?.toFixed(2) ?? '-'}%`} />
                <StatItemRow label="高波动天数"
                  value={String(intraData.layer3_aggregated.intraday_features.high_volatility_days ?? 0)} />
              </StatGrid>
            )}
          </>
        )}

        {/* Snackbar */}
        <Snackbar
          open={snackbar.open}
          autoHideDuration={3000}
          onClose={() => setSnackbar((p) => ({ ...p, open: false }))}
          anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
        >
          <Alert severity={snackbar.severity} variant="filled" sx={{ fontSize: 12 }}
            onClose={() => setSnackbar((p) => ({ ...p, open: false }))}>
            {snackbar.message}
          </Alert>
        </Snackbar>
      </Box>
    </ErrorBoundary>
  );
}

// ───────────────── 子组件 ─────────────────

/** 区块标题 */
function SectionTitle({ children }: { children: React.ReactNode }) {
  return (
    <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
      {children}
    </Typography>
  );
}

/** 统计网格 */
function StatGrid({ children, sx }: { children: React.ReactNode; sx?: object }) {
  return (
    <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1, ...sx }}>
      {children}
    </Box>
  );
}

// ───────────────── 工具函数 ─────────────────

/** 计算N天前的日期字符串 YYYY-MM-DD */
function daysAgo(n: number): string {
  const d = new Date();
  d.setDate(d.getDate() - n);
  return d.toISOString().slice(0, 10);
}

/** 累计收益图表选项（含十字光标联动） */
function chartOptions(yLabel: string, crosshairIndex: number = -1): object {
  return {
    responsive: true,
    maintainAspectRatio: false,
    interaction: {
      mode: 'index' as const,
      intersect: false,
    },
    plugins: {
      legend: { display: true, labels: { color: COLORS.textMuted, font: { size: 9 }, boxWidth: 10, padding: 8 } },
      tooltip: {
        backgroundColor: COLORS.bgSecondary,
        titleColor: COLORS.textPrimary,
        bodyColor: COLORS.textSecondary,
        borderColor: COLORS.borderColor,
        borderWidth: 1,
        callbacks: { label: (ctx: any) => `${ctx.dataset.label}: ${ctx.parsed.y.toFixed(2)}%` },
      },
      // 自定义插件：十字光标垂直线
      crosshair: {
        line: {
          color: `${COLORS.accentPrimary}60`,
          width: 1,
          dashPattern: [4, 4],
        },
        snap: {
          enabled: true,
          mode: 'x' as const,
        },
      } as any,
    },
    scales: {
      x: {
        ticks: { color: COLORS.textMuted, font: { size: 8 }, maxTicksLimit: 10, maxRotation: 0 },
        grid: { color: COLORS.borderColor }, border: { display: false },
      },
      y: {
        ticks: { color: COLORS.textMuted, font: { size: 8 }, callback: (v: number) => `${v.toFixed(1)}%` },
        grid: { color: COLORS.borderColor }, border: { display: false },
      },
    },
    // 自定义绘制：在crosshairIndex位置画垂直线
    onHover: (event: any, elements: any[]) => {
      // hover处理已在外部onMouseMove中实现
    },
  };
}

/** 月度收益图表选项（含十字光标联动，数值标签由自定义插件绘制） */
function monthOptions(crosshairIndex: number = -1): object {
  return {
    responsive: true,
    maintainAspectRatio: false,
    interaction: {
      mode: 'index' as const,
      intersect: false,
    },
    plugins: {
      legend: { display: false },
      tooltip: {
        backgroundColor: COLORS.bgSecondary,
        titleColor: COLORS.textPrimary,
        bodyColor: COLORS.textSecondary,
        borderColor: COLORS.borderColor,
        borderWidth: 1,
        callbacks: { label: (ctx: any) => `收益: ${ctx.parsed.y.toFixed(2)}%` },
      },
    },
    scales: {
      x: { ticks: { color: COLORS.textMuted, font: { size: 8 } }, grid: { display: false }, border: { display: false } },
      y: {
        ticks: { color: COLORS.textMuted, font: { size: 8 }, callback: (v: number) => `${v.toFixed(1)}%` },
        grid: { color: COLORS.borderColor }, border: { display: false },
      },
    },
  };
}
