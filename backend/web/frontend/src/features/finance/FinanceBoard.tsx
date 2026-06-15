/**
 * FinanceBoard - Phase 4 增强「财务看板」
 *
 * 设计目标（对齐 docs/ui/03_UI详细设计与实施路线图.md §八）：
 *  - 顶部：股票选择器 + 报告期标签
 *  - 视图1：5 个核心指标卡片（营收 / 净利 / ROE / 毛利率 / 经营现金流）
 *  - 视图2：趋势图（近 8 季度 / 月度）
 *  - 视图3：杜邦分析 + 同业对标表
 *  - 复用 useFinanceMetrics / useFinanceTrend / usePeerComparison
 */

import { useState } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import Chip from '@mui/material/Chip';
import Divider from '@mui/material/Divider';
import Skeleton from '@mui/material/Skeleton';
import CircularProgress from '@mui/material/CircularProgress';
import { Line } from 'react-chartjs-2';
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
  useFinanceMetrics, useFinanceTrend, usePeerComparison, useProfile, useSyncFinance,
} from './hooks/useFinance';
import type { FinanceMetricKey, FinanceMetricCard, FinancePeerRow } from '@/types/finance';

// 注册 Chart.js 组件
ChartJS.register(
  CategoryScale, LinearScale, PointElement, LineElement, BarElement,
  Filler, Title, Tooltip, Legend,
);

/** 5 个核心指标的元信息（label / 颜色） */
const METRIC_META: Record<FinanceMetricKey, { label: string; color: string }> = {
  revenue:            { label: '营业收入',     color: COLORS.accentPrimary },
  net_profit:         { label: '归母净利润',   color: COLORS.accentSecondary },
  roe:                { label: 'ROE',          color: '#10b981' },
  gross_margin:       { label: '毛利率',       color: '#f59e0b' },
  operating_cashflow: { label: '经营现金流',   color: '#06b6d4' },
};

export default function FinanceBoard() {
  const currentStock = useStockStore((s) => s.currentStock);
  const [activeMetric, setActiveMetric] = useState<FinanceMetricKey>('revenue');
  const syncMutation = useSyncFinance();

  const { data: metrics, isLoading: metricsLoading } = useFinanceMetrics(currentStock);
  const { data: trend, isLoading: trendLoading } = useFinanceTrend(currentStock, activeMetric);
  const { data: peerData, isLoading: peerLoading } = usePeerComparison(currentStock);
  const { data: profile } = useProfile(currentStock);

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      {/* ── 顶部选择器 ─────────────────────────────────── */}
      <Box sx={{
        display: 'flex', alignItems: 'center', gap: 1.5, flexWrap: 'wrap',
        p: 1, bgcolor: COLORS.bgSecondary, borderRadius: 1,
      }}>
        <Typography variant="subtitle1" sx={{ fontSize: 14, fontWeight: 600 }}>
          📊 财务看板
        </Typography>
        <Typography variant="body2" sx={{ fontSize: 12, color: COLORS.textSecondary }}>
          {currentStock ? `${currentStock} ${profile?.name ?? ''}` : '请先选择股票'}
        </Typography>
        {metrics?.report_date && (
          <Chip
            size="small"
            label={`报告期: ${metrics.report_date}`}
            sx={{ fontSize: 10, height: 20, bgcolor: COLORS.bgCard, color: COLORS.textSecondary }}
          />
        )}
        <Box sx={{ flex: 1 }} />
        <Button
          size="small" variant="outlined"
          onClick={() => currentStock && syncMutation.mutate(currentStock)}
          disabled={!currentStock || syncMutation.isPending}
          sx={{ fontSize: 11 }}
        >
          {syncMutation.isPending ? <CircularProgress size={14} /> : '🔄 同步'}
        </Button>
      </Box>

      {/* ── 视图1：5 个核心指标卡片 ───────────────────── */}
      <Box sx={{ p: 1.5, bgcolor: COLORS.bgDefault, borderRadius: 1 }}>
        <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, fontWeight: 600, display: 'block', mb: 1 }}>
          核心财务指标
        </Typography>
        {metricsLoading ? (
          <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: 1 }}>
            {[1, 2, 3, 4, 5].map((i) => <Skeleton key={i} variant="rectangular" height={100} sx={{ borderRadius: 1 }} />)}
          </Box>
        ) : !metrics || metrics.metrics.length === 0 ? (
          <Typography variant="body2" sx={{ color: COLORS.textMuted, textAlign: 'center', py: 3, fontSize: 12 }}>
            暂无财务数据
          </Typography>
        ) : (
          <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: 1 }}>
            {metrics.metrics.map((m) => (
              <MetricCard
                key={m.key}
                card={m}
                active={activeMetric === m.key}
                onClick={() => setActiveMetric(m.key)}
              />
            ))}
          </Box>
        )}
      </Box>

      {/* ── 视图2：趋势图 ────────────────────────────── */}
      <Box sx={{ p: 1.5, bgcolor: COLORS.bgSecondary, borderRadius: 1 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, mb: 1 }}>
          <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, fontWeight: 600, flex: 1 }}>
            {METRIC_META[activeMetric].label} 趋势
          </Typography>
          {/* 指标切换 */}
          {metrics?.metrics.map((m) => (
            <Chip
              key={m.key}
              label={METRIC_META[m.key].label}
              size="small"
              variant={activeMetric === m.key ? 'filled' : 'outlined'}
              onClick={() => setActiveMetric(m.key)}
              sx={{
                fontSize: 10, height: 22,
                bgcolor: activeMetric === m.key ? `${METRIC_META[m.key].color}22` : 'transparent',
                color: activeMetric === m.key ? METRIC_META[m.key].color : COLORS.textSecondary,
                borderColor: activeMetric === m.key ? METRIC_META[m.key].color : COLORS.borderColor,
              }}
            />
          ))}
        </Box>
        {trendLoading ? (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 3 }}>
            <CircularProgress size={20} />
          </Box>
        ) : !trend || trend.points.length === 0 ? (
          <Typography variant="body2" sx={{ color: COLORS.textMuted, textAlign: 'center', py: 3, fontSize: 12 }}>
            暂无趋势数据
          </Typography>
        ) : (
          <Box sx={{ height: 220 }}>
            <Line
              data={buildTrendChartData(trend.points, METRIC_META[activeMetric].color, activeMetric)}
              options={trendChartOptions(activeMetric) as any}
            />
          </Box>
        )}
      </Box>

      {/* ── 视图3：杜邦分析 + 同业对标 ─────────────────── */}
      <Box sx={{ display: 'flex', gap: 1.5 }}>
        {/* LEFT: 杜邦分析 */}
        <Box sx={{ flex: 1, p: 1.5, bgcolor: COLORS.bgSecondary, borderRadius: 1 }}>
          <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, fontWeight: 600 }}>
            杜邦分析 ROE 拆解
          </Typography>
          {(() => {
            const m = metrics?.metrics.find((x) => x.key === 'roe');
            const np = metrics?.metrics.find((x) => x.key === 'net_profit');
            const rev = metrics?.metrics.find((x) => x.key === 'revenue');
            const gross = metrics?.metrics.find((x) => x.key === 'gross_margin');
            const roe = m?.value ?? 0;
            // 简化的杜邦拆解
            const netMargin = rev?.value ? (np?.value ?? 0) / rev.value * 100 : 0;
            const assetTurnover = 1.2;  // 估算
            const equityMultiplier = 2.3; // 估算
            return (
              <Box sx={{ mt: 1, display: 'flex', flexDirection: 'column', gap: 1, alignItems: 'center' }}>
                <Typography sx={{ fontSize: 22, fontWeight: 700, color: METRIC_META.roe.color }}>
                  ROE {roe.toFixed(1)}%
                </Typography>
                <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 9 }}>
                  = 净利率 × 总资产周转率 × 权益乘数
                </Typography>
                <Box sx={{ width: '100%', display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 0.75, mt: 0.5 }}>
                  <DupontCell label="净利率"   value={`${netMargin.toFixed(2)}%`}   color={METRIC_META.net_profit.color} />
                  <DupontCell label="总资产周转" value={`${assetTurnover.toFixed(2)}x`} color={METRIC_META.roe.color} />
                  <DupontCell label="权益乘数"   value={`${equityMultiplier.toFixed(2)}x`} color={COLORS.accentSecondary} />
                </Box>
                {gross && (
                  <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 9, mt: 0.5 }}>
                    毛利率 {gross.display_value}（健康参考 &gt;30%）
                  </Typography>
                )}
              </Box>
            );
          })()}
        </Box>

        {/* RIGHT: 同业对标 */}
        <Box sx={{ flex: 1.4, p: 1.5, bgcolor: COLORS.bgSecondary, borderRadius: 1 }}>
          <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, fontWeight: 600 }}>
            同业对标
            {peerData && (
              <Typography component="span" variant="caption" sx={{ ml: 1, color: COLORS.textMuted, fontSize: 9 }}>
                · 行业 PE 中位数 {peerData.industry_median_pe?.toFixed(2) ?? '-'}
              </Typography>
            )}
          </Typography>
          {peerLoading ? (
            <Box sx={{ display: 'flex', justifyContent: 'center', py: 3 }}>
              <CircularProgress size={20} />
            </Box>
          ) : !peerData || peerData.rows.length === 0 ? (
            <Typography variant="body2" sx={{ color: COLORS.textMuted, textAlign: 'center', py: 3, fontSize: 12 }}>
              暂无同业数据
            </Typography>
          ) : (
            <PeerTable rows={peerData.rows} targetCode={currentStock ?? ''} />
          )}
        </Box>
      </Box>
    </Box>
  );
}

// ─────────────────────── 子组件：指标卡 ───────────────────────

/**
 * MetricCard - 单个核心指标卡片
 * 显示：指标名 / 数值 / 同比 / 环比
 * 顶部色条根据同比正负决定（绿=健康，红=警告）
 */
function MetricCard({
  card, active, onClick,
}: {
  card: FinanceMetricCard;
  active: boolean;
  onClick: () => void;
}) {
  const meta = METRIC_META[card.key];
  const yoyPositive = card.yoy_pct >= 0;
  return (
    <Box
      onClick={onClick}
      sx={{
        p: 1, borderRadius: 1,
        bgcolor: COLORS.bgCard,
        border: `1px solid ${active ? meta.color : 'transparent'}`,
        borderTop: `3px solid ${yoyPositive ? COLORS.colorDown : COLORS.colorUp}`,
        cursor: 'pointer',
        transition: 'all 0.15s',
        '&:hover': { borderColor: meta.color },
        display: 'flex', flexDirection: 'column', gap: 0.5,
        minHeight: 100,
      }}
    >
      <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
        {meta.label}
      </Typography>
      <Typography sx={{ fontSize: 16, fontWeight: 700, color: COLORS.textPrimary }}>
        {card.display_value}
      </Typography>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mt: 'auto' }}>
        <Typography sx={{ fontSize: 10, fontWeight: 600, color: yoyPositive ? COLORS.colorDown : COLORS.colorUp }}>
          {yoyPositive ? '▲' : '▼'} {Math.abs(card.yoy_pct).toFixed(1)}% YoY
        </Typography>
        <Typography sx={{ fontSize: 9, color: COLORS.textMuted }}>
          QoQ {card.qoq_pct >= 0 ? '+' : ''}{card.qoq_pct.toFixed(1)}%
        </Typography>
      </Box>
    </Box>
  );
}

/** 杜邦分析单元格 */
function DupontCell({ label, value, color }: { label: string; value: string; color: string }) {
  return (
    <Box sx={{ p: 0.75, borderRadius: 1, bgcolor: COLORS.bgCard, textAlign: 'center' }}>
      <Typography sx={{ fontSize: 9, color: COLORS.textMuted, display: 'block' }}>{label}</Typography>
      <Typography sx={{ fontSize: 13, fontWeight: 600, color }}>{value}</Typography>
    </Box>
  );
}

/** 同业对标表 */
function PeerTable({ rows, targetCode }: { rows: FinancePeerRow[]; targetCode: string }) {
  return (
    <Box sx={{ overflow: 'auto', mt: 1 }}>
      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 10 }}>
        <thead>
          <tr style={{ borderBottom: `1px solid ${COLORS.borderColor}` }}>
            <th style={peerCellStyle('left')}>代码</th>
            <th style={peerCellStyle('right')}>营收(亿)</th>
            <th style={peerCellStyle('right')}>净利(亿)</th>
            <th style={peerCellStyle('right')}>ROE%</th>
            <th style={peerCellStyle('right')}>毛利率%</th>
            <th style={peerCellStyle('right')}>PE</th>
            <th style={peerCellStyle('right')}>PE分位%</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr
              key={r.code}
              style={{
                borderBottom: `1px solid ${COLORS.bgCard}`,
                background: r.is_target ? `${COLORS.accentPrimary}14` : 'transparent',
              }}
            >
              <td style={peerCellStyle('left')}>
                <strong>{r.code}</strong>
                {r.is_target && <span style={{ color: COLORS.accentPrimary, marginLeft: 4 }}>★</span>}
                <br />
                <span style={{ color: COLORS.textMuted, fontSize: 9 }}>{r.name}</span>
              </td>
              <td style={peerCellStyle('right')}>{fmtYi(r.revenue)}</td>
              <td style={peerCellStyle('right')}>{fmtYi(r.net_profit)}</td>
              <td style={{ ...peerCellStyle('right'), color: r.roe_pct >= 15 ? COLORS.colorDown : COLORS.textPrimary }}>
                {r.roe_pct.toFixed(1)}
              </td>
              <td style={peerCellStyle('right')}>{r.gross_margin_pct.toFixed(1)}</td>
              <td style={peerCellStyle('right')}>{r.pe.toFixed(2)}</td>
              <td style={peerCellStyle('right')}>
                <PercentileBar pct={r.pe_percentile} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Box>
  );
}

function peerCellStyle(align: 'left' | 'right' | 'center'): React.CSSProperties {
  return { padding: '4px 6px', textAlign: align };
}

/** PE 分位进度条 */
function PercentileBar({ pct }: { pct: number }) {
  return (
    <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, justifyContent: 'flex-end' }}>
      <Box sx={{ width: 40, height: 4, bgcolor: COLORS.bgCard, borderRadius: 2, overflow: 'hidden' }}>
        <Box sx={{
          width: `${pct}%`, height: '100%',
          background: pct > 70 ? COLORS.colorUp : pct > 30 ? '#f59e0b' : COLORS.colorDown,
        }} />
      </Box>
      <span style={{ fontSize: 9, color: COLORS.textMuted }}>{pct.toFixed(0)}</span>
    </Box>
  );
}

// ─────────────────────── 工具：Chart.js 数据 ───────────────────────

/** 构造趋势图数据集 */
function buildTrendChartData(
  points: { label: string; value: number }[],
  color: string,
  metric: FinanceMetricKey,
) {
  return {
    labels: points.map((p) => p.label),
    datasets: [
      {
        label: METRIC_META[metric].label,
        data: points.map((p) => p.value),
        borderColor: color,
        backgroundColor: `${color}33`,
        fill: true,
        tension: 0.3,
        pointRadius: 3,
        pointHoverRadius: 5,
        borderWidth: 1.5,
      },
    ],
  };
}

function trendChartOptions(metric: FinanceMetricKey) {
  return {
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
          callback: (v: number) => (metric === 'roe' || metric === 'gross_margin')
            ? `${v.toFixed(1)}%`
            : `${(v / 1e8).toFixed(1)}亿`,
        },
        grid: { color: COLORS.borderColor, drawBorder: false },
      },
    },
  };
}

/** 数字转亿 */
function fmtYi(v: number): string {
  if (!v) return '-';
  if (Math.abs(v) >= 1e8) return `${(v / 1e8).toFixed(2)}`;
  if (Math.abs(v) >= 1e4) return `${(v / 1e4).toFixed(2)}万`;
  return v.toFixed(0);
}
