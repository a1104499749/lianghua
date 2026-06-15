/**
 * TradeLedger - Phase 4 增强「交易账本」
 *
 * 设计目标（对齐 docs/ui/03_UI详细设计与实施路线图.md §七）：
 *  - 顶部：4 Gauge 业绩总览（总盈亏 / 胜率 / 最大回撤 / 年化收益）
 *  - 中部：月度盈亏热力图（近 12 月）
 *  - 中部：3 Tab 切换（交易流水 / 持仓明细 / 按股统计）
 *  - 复用 useTradePerformance / useMonthlyPnl / useTrades / useHoldings
 */

import { useState } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import Divider from '@mui/material/Divider';
import CircularProgress from '@mui/material/CircularProgress';
import { COLORS } from '@/config/constants';
import { useStockStore } from '@/stores/useStockStore';
import { useAppStore } from '@/stores/useAppStore';
import {
  useTradePerformance, useMonthlyPnl, useTrades, useTradeSummary, useHoldings, useSyncTrades,
} from './hooks/useTrades';
import type { TradePerformance, MonthlyPnl, MonthlyPnlResponse, TradeRecord, HoldingRecord } from '@/types/trade';

type TabValue = 'flow' | 'holdings' | 'by_stock';

const TABS: { value: TabValue; label: string; icon: string }[] = [
  { value: 'flow',     label: '交易流水', icon: '📋' },
  { value: 'holdings', label: '持仓明细', icon: '💼' },
  { value: 'by_stock', label: '按股统计', icon: '📊' },
];

export default function TradeLedger() {
  const currentStock = useStockStore((s) => s.currentStock);
  const setCurrentStock = useStockStore((s) => s.setCurrentStock);
  const setCurrentPage = useAppStore((s) => s.setCurrentPage);

  const [tab, setTab] = useState<TabValue>('flow');
  const [filterCode, setFilterCode] = useState<string>('');

  // Phase 4: 业绩 + 热力图
  const { data: perf, isLoading: perfLoading } = useTradePerformance();
  const { data: pnlData, isLoading: pnlLoading } = useMonthlyPnl();

  // Tab 数据
  const { data: tradesData, isLoading: tradesLoading } = useTrades(
    filterCode ? { code: filterCode, pageSize: 200 } : { pageSize: 200 },
  );
  const { data: summary } = useTradeSummary();
  const { data: holdings, isLoading: holdingsLoading } = useHoldings();
  const syncMutation = useSyncTrades();

  // 计算 by-stock（来自 summary.by_stock）
  const byStock = summary?.by_stock ?? [];

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      {/* ── 顶部：4 Gauge 业绩总览 ────────────────────── */}
      <Box sx={{ p: 1.5, bgcolor: COLORS.bgDefault, borderRadius: 1 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1 }}>
          <Typography variant="subtitle1" sx={{ fontSize: 14, fontWeight: 600, flex: 1 }}>
            💰 交易账本
          </Typography>
          <Button
            size="small" variant="outlined"
            onClick={() => syncMutation.mutate()}
            disabled={syncMutation.isPending}
            startIcon={syncMutation.isPending ? <CircularProgress size={14} /> : null}
            sx={{ fontSize: 11 }}
          >
            同步
          </Button>
        </Box>
        {perfLoading ? (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 2 }}>
            <CircularProgress size={20} />
          </Box>
        ) : (
          <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 1.5 }}>
            <PerfGauge
              title="总盈亏"
              value={perf?.total_pnl ?? 0}
              unit="元"
              isPositive
            />
            <PerfGauge
              title="胜率"
              value={(perf?.win_rate ?? 0) * 100}
              unit="%"
              max={100}
              threshold={(perf?.thresholds.win_rate ?? 0.5) * 100}
              isPositive
            />
            <PerfGauge
              title="最大回撤"
              value={Math.abs(perf?.max_drawdown_pct ?? 0)}
              unit="%"
              isPositive={false}
              threshold={Math.abs(perf?.thresholds.max_drawdown ?? 10)}
            />
            <PerfGauge
              title="年化收益"
              value={perf?.annual_return_pct ?? 0}
              unit="%"
              isPositive
            />
          </Box>
        )}
        {perf && (
          <Typography variant="caption" sx={{ display: 'block', textAlign: 'center', color: COLORS.textMuted, fontSize: 10, mt: 1 }}>
            累计 {perf.total_closed_trades ?? 0} 笔 · 盈利 {perf.winning_trades ?? 0} / 亏损 {perf.losing_trades ?? 0}
          </Typography>
        )}
      </Box>

      {/* ── 月度盈亏热力图 ───────────────────────────── */}
      <Box sx={{ p: 1.5, bgcolor: COLORS.bgSecondary, borderRadius: 1 }}>
        <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, fontWeight: 600, display: 'block', mb: 1 }}>
          月度盈亏热力图
        </Typography>
        {pnlLoading ? (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 2 }}>
            <CircularProgress size={20} />
          </Box>
        ) : !pnlData || pnlData.months.length === 0 ? (
          <Typography variant="body2" sx={{ color: COLORS.textMuted, textAlign: 'center', py: 2, fontSize: 12 }}>
            暂无月度数据
          </Typography>
        ) : (
          <MonthlyHeatmap data={pnlData} />
        )}
      </Box>

      {/* ── 3 Tab 切换 ──────────────────────────────── */}
      <Box sx={{ bgcolor: COLORS.bgSecondary, borderRadius: 1, overflow: 'hidden' }}>
        {/* Tab 栏 */}
        <Box sx={{
          display: 'flex', alignItems: 'center', gap: 0.5,
          p: 1, borderBottom: `1px solid ${COLORS.borderColor}`,
        }}>
          {TABS.map((t) => (
            <Button
              key={t.value}
              size="small"
              variant={tab === t.value ? 'contained' : 'outlined'}
              onClick={() => { setTab(t.value); setFilterCode(''); }}
              sx={{ fontSize: 11 }}
            >
              {t.icon} {t.label}
            </Button>
          ))}
          <Box sx={{ flex: 1 }} />
          {tab === 'flow' && (
            <Box sx={{ display: 'flex', gap: 0.5, alignItems: 'center' }}>
              <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>代码:</Typography>
              <input
                value={filterCode}
                onChange={(e) => setFilterCode(e.target.value.trim())}
                placeholder="全部"
                style={{
                  background: COLORS.bgCard, color: COLORS.textPrimary, border: `1px solid ${COLORS.borderColor}`,
                  borderRadius: 4, padding: '2px 6px', fontSize: 11, width: 90,
                }}
              />
            </Box>
          )}
        </Box>

        {/* Tab 内容 */}
        <Box sx={{ p: 1.5 }}>
          {tab === 'flow' && (
            <FlowTab
              trades={tradesData?.trades ?? []}
              loading={tradesLoading}
              total={tradesData?.total ?? 0}
              onJumpKline={(code) => {
                setCurrentStock(code);
                setCurrentPage('indicators');
              }}
            />
          )}
          {tab === 'holdings' && (
            <HoldingsTab
              holdings={holdings ?? []}
              loading={holdingsLoading}
              onJumpKline={(code) => {
                setCurrentStock(code);
                setCurrentPage('indicators');
              }}
            />
          )}
          {tab === 'by_stock' && (
            <ByStockTab data={byStock} />
          )}
        </Box>
      </Box>
    </Box>
  );
}

// ─────────────────────── 业绩 Gauge ───────────────────────

/**
 * PerfGauge - 业绩总览的半圆 Gauge
 * - 接受任意单位（元 / %）
 * - isPositive=true 时 value>0 用绿色，false 时 value>0 用红色
 */
function PerfGauge({
  title, value, max = 100, unit = '', threshold, isPositive,
}: {
  title: string;
  value: number;
  max?: number;
  unit?: string;
  threshold?: number;
  isPositive: boolean;
}) {
  const ratio = Math.max(0, Math.min(1, value / max));
  // 颜色：正向指标 value>=0 绿，负向 value>=0 红
  const color = isPositive
    ? (value >= 0 ? COLORS.colorDown : COLORS.colorUp)
    : (value >= 0 ? COLORS.colorUp : COLORS.colorDown);
  // 半圆弧几何
  const cx = 60, cy = 60, r = 48;
  const startAngle = Math.PI;
  const endAngle   = 2 * Math.PI;
  const valueAngle = startAngle + (endAngle - startAngle) * ratio;
  const arc = (a0: number, a1: number) => {
    const x0 = cx + r * Math.cos(a0);
    const y0 = cy + r * Math.sin(a0);
    const x1 = cx + r * Math.cos(a1);
    const y1 = cy + r * Math.sin(a1);
    const large = a1 - a0 > Math.PI ? 1 : 0;
    return `M ${x0} ${y0} A ${r} ${r} 0 ${large} 1 ${x1} ${y1}`;
  };
  return (
    <Box sx={{
      p: 1, borderRadius: 1, bgcolor: COLORS.bgCard,
      display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 0.5,
    }}>
      <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, fontWeight: 500 }}>
        {title}
      </Typography>
      <Box sx={{ position: 'relative', width: 120, height: 70 }}>
        <svg width="120" height="70" viewBox="0 0 120 70">
          <path d={arc(startAngle, endAngle)} fill="none" stroke={COLORS.borderColor} strokeWidth="8" strokeLinecap="round" />
          <path d={arc(startAngle, valueAngle)} fill="none" stroke={color} strokeWidth="8" strokeLinecap="round" />
          {threshold != null && threshold > 0 && (() => {
            const t = startAngle + (endAngle - startAngle) * Math.min(1, threshold / max);
            const tx = cx + r * Math.cos(t);
            const ty = cy + r * Math.sin(t);
            return <line x1={cx} y1={cy} x2={tx} y2={ty} stroke={COLORS.textMuted} strokeWidth="1" strokeDasharray="2 2" opacity={0.5} />;
          })()}
        </svg>
        <Box sx={{
          position: 'absolute', bottom: 0, left: 0, right: 0,
          display: 'flex', justifyContent: 'center',
        }}>
          <Typography sx={{ fontWeight: 700, fontSize: 16, color }}>
            {value >= 0 ? '' : ''}{value.toFixed(unit === '%' || unit === '元' ? 1 : 0)}{unit}
          </Typography>
        </Box>
      </Box>
      <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 9 }}>
        {threshold != null ? `阈值 ${threshold}${unit}` : ''}
      </Typography>
    </Box>
  );
}

// ─────────────────────── 月度热力图 ───────────────────────

/**
 * MonthlyHeatmap - 月度盈亏热力图
 * 颜色映射：深绿（+大）→ 绿 → 黄（±小）→ 红 → 深红（-大）
 */
function MonthlyHeatmap({ data }: { data: MonthlyPnlResponse }) {
  const { months, min_pnl, max_pnl } = data;
  if (months.length === 0) return null;
  const absMax = Math.max(Math.abs(max_pnl), Math.abs(min_pnl), 1);

  return (
    <Box>
      <Box sx={{
        display: 'grid',
        gridTemplateColumns: `repeat(${months.length}, 1fr)`,
        gap: 0.5,
      }}>
        {months.map((m) => (
          <HeatmapCell key={m.year_month} m={m} absMax={absMax} />
        ))}
      </Box>
      {/* 图例 */}
      <Box sx={{
        display: 'flex', alignItems: 'center', gap: 0.5, mt: 1,
        justifyContent: 'center',
      }}>
        <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 9 }}>亏损</Typography>
        <Box sx={{ display: 'flex', height: 8, borderRadius: 1, overflow: 'hidden' }}>
          <Box sx={{ width: 24, bgcolor: COLORS.colorUp, opacity: 1 }} />
          <Box sx={{ width: 24, bgcolor: COLORS.colorUp, opacity: 0.6 }} />
          <Box sx={{ width: 24, bgcolor: COLORS.colorUp, opacity: 0.3 }} />
          <Box sx={{ width: 24, bgcolor: COLORS.textMuted, opacity: 0.3 }} />
          <Box sx={{ width: 24, bgcolor: COLORS.colorDown, opacity: 0.3 }} />
          <Box sx={{ width: 24, bgcolor: COLORS.colorDown, opacity: 0.6 }} />
          <Box sx={{ width: 24, bgcolor: COLORS.colorDown, opacity: 1 }} />
        </Box>
        <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 9 }}>盈利</Typography>
      </Box>
    </Box>
  );
}

/** 单个热力图单元格 */
function HeatmapCell({ m, absMax }: { m: MonthlyPnl; absMax: number }) {
  const ratio = m.pnl / absMax;  // [-1, 1]
  const absRatio = Math.abs(ratio);
  const color = m.pnl >= 0 ? COLORS.colorDown : COLORS.colorUp;
  const opacity = 0.2 + absRatio * 0.8;
  return (
    <Box
      title={`${m.year_month}: ${m.pnl >= 0 ? '+' : ''}${m.pnl.toFixed(0)} (${m.trade_count}笔)`}
      sx={{
        bgcolor: color,
        opacity,
        borderRadius: 0.5,
        p: 0.5,
        minHeight: 56,
        display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
        cursor: 'pointer',
        transition: 'transform 0.15s',
        '&:hover': { transform: 'scale(1.05)' },
      }}
    >
      <Typography sx={{ fontSize: 9, color: COLORS.bgPrimary, fontWeight: 600 }}>
        {m.year_month.slice(5)}月
      </Typography>
      <Typography sx={{ fontSize: 10, color: COLORS.bgPrimary, fontWeight: 700, mt: 0.25 }}>
        {m.pnl >= 0 ? '+' : ''}{m.pnl >= 1e4 ? `${(m.pnl / 1e4).toFixed(1)}万` : m.pnl.toFixed(0)}
      </Typography>
    </Box>
  );
}

// ─────────────────────── Tab1: 交易流水 ───────────────────────

function FlowTab({
  trades, loading, total, onJumpKline,
}: {
  trades: TradeRecord[];
  loading: boolean;
  total: number;
  onJumpKline: (code: string) => void;
}) {
  if (loading) {
    return <Box sx={{ display: 'flex', justifyContent: 'center', py: 3 }}><CircularProgress size={20} /></Box>;
  }
  if (trades.length === 0) {
    return (
      <Typography variant="body2" sx={{ color: COLORS.textMuted, textAlign: 'center', py: 3, fontSize: 12 }}>
        暂无交易记录
      </Typography>
    );
  }
  return (
    <Box>
      <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, display: 'block', mb: 0.5 }}>
        共 {total} 笔 · 显示前 {trades.length} 笔
      </Typography>
      <Box sx={{ overflow: 'auto', maxHeight: 360 }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 11 }}>
          <thead>
            <tr style={{ borderBottom: `1px solid ${COLORS.borderColor}` }}>
              <th style={thStyle('left')}>日期</th>
              <th style={thStyle('left')}>代码</th>
              <th style={thStyle('left')}>名称</th>
              <th style={thStyle('left')}>方向</th>
              <th style={thStyle('right')}>价格</th>
              <th style={thStyle('right')}>数量</th>
              <th style={thStyle('right')}>金额</th>
            </tr>
          </thead>
          <tbody>
            {trades.map((t) => (
              <tr key={t.id} style={{ borderBottom: `1px solid ${COLORS.bgCard}` }}>
                <td style={tdStyle('left')}>{t.settle_date}</td>
                <td
                  style={{ ...tdStyle('left'), cursor: 'pointer', color: COLORS.accentPrimary }}
                  onClick={() => onJumpKline(t.code)}
                >
                  {t.code}
                </td>
                <td style={tdStyle('left')}>{t.name}</td>
                <td style={tdStyle('left')}>
                  <span style={{
                    display: 'inline-block', padding: '1px 5px', borderRadius: 3, fontSize: 10,
                    background: `${directionColor(t.direction)}22`,
                    color: directionColor(t.direction),
                  }}>
                    {directionLabel(t.direction)}
                  </span>
                </td>
                <td style={tdStyle('right')}>{t.price.toFixed(3)}</td>
                <td style={tdStyle('right')}>{t.quantity}</td>
                <td style={tdStyle('right')}>{t.amount.toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Box>
    </Box>
  );
}

function directionLabel(d: string): string {
  return d === 'buy' ? '买入' : d === 'sell' ? '卖出' : '其他';
}
function directionColor(d: string): string {
  return d === 'buy' ? COLORS.colorUp : d === 'sell' ? COLORS.colorDown : COLORS.textMuted;
}

// ─────────────────────── Tab2: 持仓明细 ───────────────────────

function HoldingsTab({
  holdings, loading, onJumpKline,
}: {
  holdings: HoldingRecord[];
  loading: boolean;
  onJumpKline: (code: string) => void;
}) {
  if (loading) {
    return <Box sx={{ display: 'flex', justifyContent: 'center', py: 3 }}><CircularProgress size={20} /></Box>;
  }
  if (holdings.length === 0) {
    return (
      <Typography variant="body2" sx={{ color: COLORS.textMuted, textAlign: 'center', py: 3, fontSize: 12 }}>
        暂无持仓
      </Typography>
    );
  }
  return (
    <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: 1 }}>
      {holdings.map((h) => (
        <HoldingCard key={h.code} holding={h} onJumpKline={() => onJumpKline(h.code)} />
      ))}
    </Box>
  );
}

function HoldingCard({ holding, onJumpKline }: { holding: HoldingRecord; onJumpKline: () => void }) {
  const pnlColor = holding.unrealized_pnl >= 0 ? COLORS.colorUp : COLORS.colorDown;
  return (
    <Box sx={{
      p: 1.5, borderRadius: 1, bgcolor: COLORS.bgCard,
      display: 'flex', flexDirection: 'column', gap: 0.5,
    }}>
      <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
        <Box>
          <Typography sx={{ fontSize: 12, fontWeight: 600, cursor: 'pointer' }} onClick={onJumpKline}>
            {holding.code}
          </Typography>
          <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>{holding.name}</Typography>
        </Box>
        <Box sx={{ textAlign: 'right' }}>
          <Typography sx={{ fontSize: 12, fontWeight: 600 }}>{holding.current_price.toFixed(2)}</Typography>
          <Typography sx={{ fontSize: 10, color: pnlColor, fontWeight: 600 }}>
            {holding.unrealized_pnl >= 0 ? '+' : ''}{holding.unrealized_pnl_pct.toFixed(2)}%
          </Typography>
        </Box>
      </Box>
      <Divider sx={{ my: 0.5 }} />
      <Box sx={{ display: 'flex', justifyContent: 'space-between', fontSize: 10, color: COLORS.textMuted }}>
        <span>数量: {holding.quantity}</span>
        <span>成本: {holding.avg_cost.toFixed(3)}</span>
        <span>市值: {formatMoney(holding.market_value)}</span>
      </Box>
    </Box>
  );
}

// ─────────────────────── Tab3: 按股统计 ───────────────────────

function ByStockTab({ data }: { data: Array<{ code: string; name: string; trade_count: number; buy_amount: number; sell_amount: number; net_amount: number }> }) {
  if (data.length === 0) {
    return (
      <Typography variant="body2" sx={{ color: COLORS.textMuted, textAlign: 'center', py: 3, fontSize: 12 }}>
        暂无按股统计
      </Typography>
    );
  }
  return (
    <Box sx={{ overflow: 'auto', maxHeight: 360 }}>
      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 11 }}>
        <thead>
          <tr style={{ borderBottom: `1px solid ${COLORS.borderColor}` }}>
            <th style={thStyle('left')}>代码</th>
            <th style={thStyle('left')}>名称</th>
            <th style={thStyle('right')}>笔数</th>
            <th style={thStyle('right')}>买入金额</th>
            <th style={thStyle('right')}>卖出金额</th>
            <th style={thStyle('right')}>净额</th>
          </tr>
        </thead>
        <tbody>
          {data.map((s) => (
            <tr key={s.code} style={{ borderBottom: `1px solid ${COLORS.bgCard}` }}>
              <td style={tdStyle('left')}>{s.code}</td>
              <td style={tdStyle('left')}>{s.name}</td>
              <td style={tdStyle('right')}>{s.trade_count}</td>
              <td style={tdStyle('right')}>{formatMoney(s.buy_amount)}</td>
              <td style={tdStyle('right')}>{formatMoney(s.sell_amount)}</td>
              <td style={{
                ...tdStyle('right'),
                color: s.net_amount >= 0 ? COLORS.colorUp : COLORS.colorDown,
                fontWeight: 600,
              }}>
                {s.net_amount >= 0 ? '+' : ''}{formatMoney(s.net_amount)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Box>
  );
}

// ─────────────────────── 通用样式 ───────────────────────

function thStyle(align: 'left' | 'right' | 'center'): React.CSSProperties {
  return {
    padding: '4px 8px', textAlign: align, fontWeight: 600,
    color: COLORS.textSecondary, fontSize: 10,
  };
}
function tdStyle(align: 'left' | 'right' | 'center'): React.CSSProperties {
  return { padding: '4px 8px', textAlign: align };
}

function formatMoney(v: number): string {
  if (!v && v !== 0) return '-';
  if (Math.abs(v) >= 1e8) return `${(v / 1e8).toFixed(2)}亿`;
  if (Math.abs(v) >= 1e4) return `${(v / 1e4).toFixed(2)}万`;
  return v.toFixed(2);
}
