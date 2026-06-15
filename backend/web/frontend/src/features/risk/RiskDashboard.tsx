/**
 * RiskDashboard - Phase 4 增强「风险仪表盘」
 *
 * 设计目标（对齐 docs/ui/03_UI详细设计与实施路线图.md §六）：
 *  - 顶部：标题栏 + 刷新 / 配置 / 导出
 *  - 上半：4 Gauge 实时数据（总暴露度 / 集中度 / 止损触发率 / 活跃预警数）
 *  - 中部：持仓风险明细表
 *  - 下半：风控规则配置（Accordion 折叠，包含 Preset + StopLoss + TakeProfit + Position + Drawdown）
 *  - 复用 useRiskDashboard / useRiskConfig / useHoldings
 */

import { useEffect, useState } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import Divider from '@mui/material/Divider';
import Accordion from '@mui/material/Accordion';
import AccordionSummary from '@mui/material/AccordionSummary';
import AccordionDetails from '@mui/material/AccordionDetails';
import CircularProgress from '@mui/material/CircularProgress';
import Slider from '@mui/material/Slider';
import RefreshIcon from '@mui/icons-material/Refresh';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import { COLORS } from '@/config/constants';
import {
  useRiskConfig, useUpdateRiskConfig, useResetRiskConfig, useRiskDashboard,
} from './hooks/useRisk';
import { useHoldings } from '@/features/trades/hooks/useTrades';
import PresetSelector from './components/PresetSelector';
import StopLossConfig from './components/StopLossConfig';
import PositionCalculator from './components/PositionCalculator';
import type { RiskConfig } from '@/types/risk';
import { DEFAULT_RISK_CONFIG } from '@/types/risk';
import type { HoldingRecord } from '@/types/trade';

export default function RiskDashboard() {
  const { data: config, isLoading, refetch: refetchConfig } = useRiskConfig();
  const { data: dashboard, isLoading: dashLoading, refetch: refetchDash } = useRiskDashboard();
  const { data: holdings, isLoading: holdingsLoading } = useHoldings();
  const updateConfig = useUpdateRiskConfig();
  const resetConfig = useResetRiskConfig();
  const [localConfig, setLocalConfig] = useState<RiskConfig>(DEFAULT_RISK_CONFIG);

  useEffect(() => {
    if (config) setLocalConfig(config);
  }, [config]);

  const handleRefresh = () => {
    refetchConfig();
    refetchDash();
  };

  const handleSave = () => {
    updateConfig.mutate(localConfig);
  };

  const handleReset = () => {
    resetConfig.mutate(undefined, {
      onSuccess: (data) => setLocalConfig(data ?? DEFAULT_RISK_CONFIG),
      onError: () => setLocalConfig(DEFAULT_RISK_CONFIG),
    });
  };

  if (isLoading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}>
        <CircularProgress size={24} />
      </Box>
    );
  }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      {/* ── 顶部标题栏 ─────────────────────────────────── */}
      <Box sx={{
        display: 'flex', alignItems: 'center', gap: 1,
        p: 1, bgcolor: COLORS.bgSecondary, borderRadius: 1,
      }}>
        <Typography variant="subtitle1" sx={{ fontSize: 14, fontWeight: 600, flex: 1 }}>
          🛡️ 风险仪表盘
        </Typography>
        <Button
          size="small" variant="outlined" startIcon={<RefreshIcon fontSize="small" />}
          onClick={handleRefresh}
          sx={{ fontSize: 11 }}
        >
          刷新
        </Button>
        <Button
          size="small" variant="outlined" disabled sx={{ fontSize: 11 }}
        >
          ⚙️ 配置
        </Button>
        <Button
          size="small" variant="outlined" disabled sx={{ fontSize: 11 }}
        >
          📥 导出
        </Button>
      </Box>

      {/* ── 上半：4 Gauge 实时风险概览 ───────────────────── */}
      <Box sx={{ p: 1.5, bgcolor: COLORS.bgDefault, borderRadius: 1 }}>
        {dashLoading && !dashboard ? (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 3 }}>
            <CircularProgress size={20} />
          </Box>
        ) : (
          <Box sx={{
            display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)',
            gap: 1.5,
          }}>
            <Gauge
              title="总风险暴露度"
              value={dashboard?.total_exposure_pct ?? 0}
              max={100}
              unit="%"
              threshold={dashboard?.thresholds.exposure ?? 80}
              invertColor // 越大越危险
            />
            <Gauge
              title="持仓风险集中度"
              value={dashboard?.concentration_pct ?? 0}
              max={100}
              unit="%"
              threshold={dashboard?.thresholds.concentration ?? 50}
              invertColor
            />
            <Gauge
              title="止损风险触发率"
              value={dashboard?.stop_loss_triggered_pct ?? 0}
              max={100}
              unit="%"
              threshold={dashboard?.thresholds.stop_loss ?? 20}
              invertColor
            />
            <NumberBadge
              title="活跃预警数"
              value={dashboard?.active_alerts ?? 0}
              danger={(dashboard?.active_alerts ?? 0) > 0}
            />
          </Box>
        )}
      </Box>

      {/* ── 中部：持仓风险明细表 ────────────────────────── */}
      <Box sx={{ p: 1.5, bgcolor: COLORS.bgSecondary, borderRadius: 1 }}>
        <Typography variant="subtitle2" sx={{ fontSize: 12, fontWeight: 600, mb: 1 }}>
          持仓风险明细
          {dashboard && (
            <Typography component="span" variant="caption" sx={{ ml: 1, color: COLORS.textMuted, fontSize: 10 }}>
              · {dashboard.position_count ?? 0} 只持仓 · 市值 {formatMoney(dashboard.total_market_value ?? 0)}
            </Typography>
          )}
        </Typography>
        {holdingsLoading ? (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 2 }}>
            <CircularProgress size={20} />
          </Box>
        ) : !holdings || holdings.length === 0 ? (
          <Typography variant="body2" sx={{ color: COLORS.textMuted, textAlign: 'center', py: 2, fontSize: 11 }}>
            暂无持仓数据
          </Typography>
        ) : (
          <HoldingsRiskTable holdings={holdings} stopLossPct={config?.stop_loss.pct ?? 5} />
        )}
      </Box>

      {/* ── 下半：风控规则配置（Accordion 折叠） ────────── */}
      <Accordion
        disableGutters
        sx={{
          bgcolor: COLORS.bgSecondary,
          border: `1px solid ${COLORS.borderColor}`,
          borderRadius: '8px !important',
          '&:before': { display: 'none' },
        }}
      >
        <AccordionSummary expandIcon={<ExpandMoreIcon />}>
          <Typography variant="subtitle2" sx={{ fontSize: 12, fontWeight: 600 }}>
            风控规则配置
          </Typography>
        </AccordionSummary>
        <AccordionDetails sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
          {/* 预设 */}
          <PresetSelector />
          <Divider />
          {/* 止损 */}
          <StopLossConfig
            config={localConfig.stop_loss}
            onChange={(stop_loss) => setLocalConfig({ ...localConfig, stop_loss })}
          />
          <Divider />
          {/* 止盈 */}
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
            <Typography variant="subtitle2" sx={{ fontSize: 12, fontWeight: 500 }}>
              止盈配置
            </Typography>
            <Box>
              <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
                止盈比例: {localConfig.take_profit.pct}%
              </Typography>
              <Slider
                value={localConfig.take_profit.pct}
                onChange={(_, v) =>
                  setLocalConfig({
                    ...localConfig,
                    take_profit: { ...localConfig.take_profit, pct: v as number },
                  })
                }
                min={5} max={50} step={1} size="small" sx={{ mt: 0.5 }}
              />
            </Box>
          </Box>
          <Divider />
          {/* 仓位 */}
          <PositionCalculator
            config={localConfig.position}
            onChange={(position) => setLocalConfig({ ...localConfig, position })}
          />
          <Divider />
          {/* 回撤 */}
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
            <Typography variant="subtitle2" sx={{ fontSize: 12, fontWeight: 500 }}>
              回撤控制
            </Typography>
            <Box>
              <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
                最大回撤: {localConfig.drawdown.max_drawdown_pct}%
              </Typography>
              <Slider
                value={localConfig.drawdown.max_drawdown_pct}
                onChange={(_, v) =>
                  setLocalConfig({
                    ...localConfig,
                    drawdown: { ...localConfig.drawdown, max_drawdown_pct: v as number },
                  })
                }
                min={5} max={30} step={1} size="small" sx={{ mt: 0.5 }}
              />
            </Box>
            <Box>
              <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
                连续亏损限制: {localConfig.drawdown.consecutive_loss_limit} 次
              </Typography>
              <Slider
                value={localConfig.drawdown.consecutive_loss_limit}
                onChange={(_, v) =>
                  setLocalConfig({
                    ...localConfig,
                    drawdown: { ...localConfig.drawdown, consecutive_loss_limit: v as number },
                  })
                }
                min={1} max={10} step={1} size="small" sx={{ mt: 0.5 }}
              />
            </Box>
            <Box>
              <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
                冷却期: {localConfig.drawdown.cooldown_days} 天
              </Typography>
              <Slider
                value={localConfig.drawdown.cooldown_days}
                onChange={(_, v) =>
                  setLocalConfig({
                    ...localConfig,
                    drawdown: { ...localConfig.drawdown, cooldown_days: v as number },
                  })
                }
                min={1} max={14} step={1} size="small" sx={{ mt: 0.5 }}
              />
            </Box>
          </Box>
          <Divider />
          {/* 操作 */}
          <Box sx={{ display: 'flex', gap: 1 }}>
            <Button
              variant="contained" size="small" onClick={handleSave}
              disabled={updateConfig.isPending}
              sx={{ flex: 1 }}
            >
              {updateConfig.isPending ? <CircularProgress size={14} /> : '💾 保存配置'}
            </Button>
            <Button
              variant="outlined" size="small" onClick={handleReset}
              disabled={resetConfig.isPending}
            >
              ⟲ 重置
            </Button>
          </Box>
          {updateConfig.isSuccess && (
            <Typography variant="caption" sx={{ color: COLORS.colorDown, textAlign: 'center', fontSize: 11 }}>
              ✓ 配置已保存
            </Typography>
          )}
        </AccordionDetails>
      </Accordion>
    </Box>
  );
}

// ─────────────────────── 子组件：Gauge ───────────────────────

/**
 * Gauge - 半圆弧形进度指示器
 * - value/max 决定弧长
 * - 颜色按 value/threshold 三段（绿/黄/红）
 * - invertColor=true 表示越大越危险（适用风险指标）
 */
function Gauge({
  title, value, max = 100, unit = '%', threshold, invertColor = false,
}: {
  title: string;
  value: number;
  max?: number;
  unit?: string;
  threshold: number;
  invertColor?: boolean;
}) {
  // 颜色档位
  const ratio = Math.max(0, Math.min(1, value / max));
  let color: string;
  let level: 'low' | 'mid' | 'high';
  if (invertColor) {
    // 越大越危险
    if (ratio * 100 < threshold * 0.5)        { color = COLORS.colorDown;  level = 'low';  }
    else if (ratio * 100 < threshold)         { color = '#f59e0b';          level = 'mid';  }
    else                                       { color = COLORS.colorUp;    level = 'high'; }
  } else {
    // 越大越好
    if (ratio * 100 > threshold)              { color = COLORS.colorDown;  level = 'low';  }
    else if (ratio * 100 > threshold * 0.5)   { color = '#f59e0b';          level = 'mid';  }
    else                                       { color = COLORS.colorUp;    level = 'high'; }
  }
  // 半圆弧几何参数
  const cx = 60, cy = 60, r = 48;
  const startAngle = Math.PI;          // 180°
  const endAngle   = 2 * Math.PI;     // 0°（顺时针扫过半圆）
  const valueAngle = startAngle + (endAngle - startAngle) * ratio;
  // 弧路径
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
      p: 1.5, borderRadius: 1, bgcolor: COLORS.bgCard,
      display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 0.5,
    }}>
      <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, fontWeight: 500 }}>
        {title}
      </Typography>
      <Box sx={{ position: 'relative', width: 120, height: 70 }}>
        <svg width="120" height="70" viewBox="0 0 120 70">
          {/* 背景弧 */}
          <path d={arc(startAngle, endAngle)} fill="none" stroke={COLORS.borderColor} strokeWidth="8" strokeLinecap="round" />
          {/* 数值弧 */}
          <path d={arc(startAngle, valueAngle)} fill="none" stroke={color} strokeWidth="8" strokeLinecap="round" />
          {/* 阈值刻度（虚线） */}
          {(() => {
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
          <Typography sx={{ fontWeight: 700, fontSize: 18, color }}>
            {value.toFixed(1)}{unit}
          </Typography>
        </Box>
      </Box>
      <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 9 }}>
        阈值: {threshold}{unit} ·{' '}
        <span style={{ color }}>
          {level === 'high' ? '正常' : level === 'mid' ? '注意' : '警告'}
        </span>
      </Typography>
    </Box>
  );
}

/**
 * NumberBadge - 数字徽章（活跃预警数）
 */
function NumberBadge({ title, value, danger }: { title: string; value: number; danger: boolean }) {
  return (
    <Box sx={{
      p: 1.5, borderRadius: 1, bgcolor: COLORS.bgCard,
      display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 0.5,
      borderTop: `3px solid ${danger ? COLORS.colorUp : COLORS.colorDown}`,
    }}>
      <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, fontWeight: 500 }}>
        {title}
      </Typography>
      <Typography sx={{
        fontWeight: 700, fontSize: 28,
        color: danger ? COLORS.colorUp : COLORS.colorDown,
      }}>
        {value}
      </Typography>
      <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 9 }}>
        {danger ? '⚠️ 存在风险事件' : '✅ 当前无预警'}
      </Typography>
    </Box>
  );
}

// ─────────────────────── 持仓风险表 ───────────────────────

const RISK_GRADES: { min: number; max: number; label: string; color: string }[] = [
  { min: -Infinity, max: -10, label: '高',   color: COLORS.colorUp },
  { min: -10,        max: -3,  label: '中',   color: '#f59e0b' },
  { min: -3,         max: 0,   label: '低',   color: COLORS.colorDown },
  { min: 0,          max: Infinity, label: '无', color: COLORS.textMuted },
];

/**
 * 持仓风险明细表：代码 / 名称 / 仓位% / 盈亏% / 止损价 / 风险等级
 */
function HoldingsRiskTable({ holdings, stopLossPct }: { holdings: HoldingRecord[]; stopLossPct: number }) {
  const totalValue = holdings.reduce((s, h) => s + h.market_value, 0) || 1;
  return (
    <Box sx={{ overflow: 'auto', maxHeight: 300 }}>
      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 11 }}>
        <thead>
          <tr style={{ borderBottom: `1px solid ${COLORS.borderColor}` }}>
            <th style={cellStyle('left')}>代码</th>
            <th style={cellStyle('left')}>名称</th>
            <th style={cellStyle('right')}>仓位%</th>
            <th style={cellStyle('right')}>盈亏%</th>
            <th style={cellStyle('right')}>止损价</th>
            <th style={cellStyle('center')}>风险等级</th>
          </tr>
        </thead>
        <tbody>
          {holdings.map((h) => {
            const posPct = (h.market_value / totalValue) * 100;
            const stopLossPrice = h.avg_cost * (1 - stopLossPct / 100);
            const pnl = h.unrealized_pnl_pct;
            const grade = RISK_GRADES.find((g) => pnl >= g.min && pnl < g.max) ?? RISK_GRADES[3];
            return (
              <tr key={h.code} style={{ borderBottom: `1px solid ${COLORS.bgCard}` }}>
                <td style={cellStyle('left')}>{h.code}</td>
                <td style={cellStyle('left')}>{h.name}</td>
                <td style={cellStyle('right')}>{posPct.toFixed(1)}%</td>
                <td style={{ ...cellStyle('right'), color: pnl >= 0 ? COLORS.colorUp : COLORS.colorDown }}>
                  {pnl >= 0 ? '+' : ''}{pnl.toFixed(2)}%
                </td>
                <td style={cellStyle('right')}>{stopLossPrice.toFixed(2)}</td>
                <td style={cellStyle('center')}>
                  <span style={{
                    display: 'inline-block', padding: '2px 6px', borderRadius: 4,
                    fontSize: 10, fontWeight: 500,
                    background: `${grade.color}22`, color: grade.color,
                  }}>
                    {grade.label === '无' ? '🟢' : grade.label === '低' ? '🟢' : grade.label === '中' ? '🟡' : '🔴'} {grade.label}
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </Box>
  );
}

function cellStyle(align: 'left' | 'right' | 'center'): React.CSSProperties {
  return { padding: '6px 8px', textAlign: align, fontWeight: 500 };
}

function formatMoney(v: number): string {
  if (Math.abs(v) >= 1e8) return `${(v / 1e8).toFixed(2)}亿`;
  if (Math.abs(v) >= 1e4) return `${(v / 1e4).toFixed(2)}万`;
  return v.toFixed(2);
}
