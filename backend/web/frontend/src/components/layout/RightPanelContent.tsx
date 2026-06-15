/**
 * RightPanelContent - 智能上下文面板（6 态状态机）
 *
 * 设计理念（对齐 docs/ui/03_UI详细设计与实施路线图.md §九）：
 * RightPanel 不再是固定 3 个 Tab，而是根据 LeftPanel 当前选中的模块
 * 动态渲染不同内容。LeftPanel 选择变化时整个右侧栏内容整体切换。
 *
 * 状态映射：
 *   ① indicators  → K线工具 / 实时信号 / 快捷操作
 *   ② factor-hub  → 信号订阅 / 因子配置 / 用户笔记
 *   ③ backtest    → 回测参数 / 历史记录 / 用户笔记
 *   ④ risk        → 风险预警 / 风控配置 / 用户笔记
 *   ⑤ trades      → 交易备注 / 导出工具 / 用户笔记
 *   ⑥ finance     → 对标分析 / 导出财报 / 用户笔记
 *
 * 设计要点：
 * - 每个上下文使用一个独立的 Tab 状态（保持独立 UI 状态）
 * - 共用的"用户笔记"复用 NotePanel，其它面板各自定制
 * - 折叠态：宽度 48px，仅显示当前模块图标
 */

import { useState, useEffect, useCallback } from 'react';
import Box from '@mui/material/Box';
import Tab from '@mui/material/Tab';
import Tabs from '@mui/material/Tabs';
import Typography from '@mui/material/Typography';
import IconButton from '@mui/material/IconButton';
import Button from '@mui/material/Button';
import Divider from '@mui/material/Divider';
import Stack from '@mui/material/Stack';
import Chip from '@mui/material/Chip';
import Switch from '@mui/material/Switch';
import Slider from '@mui/material/Slider';
import FormControlLabel from '@mui/material/FormControlLabel';
import TextField from '@mui/material/TextField';
import MenuItem from '@mui/material/MenuItem';
import Select from '@mui/material/Select';
import FormControl from '@mui/material/FormControl';
import InputLabel from '@mui/material/InputLabel';
import LinearProgress from '@mui/material/LinearProgress';
import Tooltip from '@mui/material/Tooltip';
import Checkbox from '@mui/material/Checkbox';
import ShowChartIcon from '@mui/icons-material/ShowChart';
import NotificationsActiveIcon from '@mui/icons-material/NotificationsActive';
import FlashOnIcon from '@mui/icons-material/FlashOn';
import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import ChevronLeftIcon from '@mui/icons-material/ChevronLeft';
import ScienceIcon from '@mui/icons-material/Science';
import DownloadIcon from '@mui/icons-material/Download';
import EditNoteIcon from '@mui/icons-material/EditNote';
import CalculateIcon from '@mui/icons-material/Calculate';
import HistoryIcon from '@mui/icons-material/History';
import WarningAmberIcon from '@mui/icons-material/WarningAmber';
import SettingsIcon from '@mui/icons-material/Settings';
import StickyNote2Icon from '@mui/icons-material/StickyNote2';
import ReceiptLongIcon from '@mui/icons-material/ReceiptLong';
import ImportExportIcon from '@mui/icons-material/ImportExport';
import CompareArrowsIcon from '@mui/icons-material/CompareArrows';
import PictureAsPdfIcon from '@mui/icons-material/PictureAsPdf';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import BiotechIcon from '@mui/icons-material/Biotech';
import ShieldIcon from '@mui/icons-material/Shield';
import AccountBalanceWalletIcon from '@mui/icons-material/AccountBalanceWallet';
import AssessmentIcon from '@mui/icons-material/Assessment';
import { COLORS, LAYOUT } from '@/config/constants';
import { useAppStore } from '@/stores/useAppStore';
import { useStockStore } from '@/stores/useStockStore';
import { useRiskStore } from '@/stores/useRiskStore';
import { useIndicatorStore } from '@/stores/useIndicatorStore';
import PeriodSelector from '@/features/kline/PeriodSelector';
import DataFetchPanel from './DataFetchPanel';
import NotesPanel from './NotesPanel';
import SignalAlertPanel from '@/features/alert/components/SignalAlertPanel';
import SignalSubscriptionPanel from '@/features/event/components/SignalSubscriptionPanel';
import StopLossConfig from '@/features/risk/components/StopLossConfig';
import PresetSelector from '@/features/risk/components/PresetSelector';
import { useRiskConfig } from '@/features/risk/hooks/useRisk';
import { useBacktestResults } from '@/features/backtest/hooks/useBacktest';
import type { KLinePeriod } from '@/types/common';
import type { RiskMarker, RiskMarkerKind } from '@/types/kline';
import { DEFAULT_RISK_CONFIG, type RiskConfig } from '@/types/risk';

// ════════════════════════════════════════════════════════════════════════
// Module context types
// ════════════════════════════════════════════════════════════════════════

type ModuleId = 'indicators' | 'factor-hub' | 'backtest' | 'risk' | 'trades' | 'finance';

interface ModuleMeta {
  id: ModuleId;
  label: string;
  icon: React.ElementType;
  /** Per-context tab definitions. */
  tabs: { key: string; label: string; icon: React.ElementType }[];
}

const MODULES: ModuleMeta[] = [
  {
    id: 'indicators',
    label: 'K线工作台',
    icon: TrendingUpIcon,
    tabs: [
      { key: 'tools',   label: 'K线工具', icon: ShowChartIcon },
      { key: 'signals', label: '实时信号', icon: NotificationsActiveIcon },
      { key: 'fetch',   label: '快捷操作', icon: FlashOnIcon },
    ],
  },
  {
    id: 'factor-hub',
    label: '因子中心',
    icon: BiotechIcon,
    tabs: [
      { key: 'subscribe', label: '信号订阅', icon: NotificationsActiveIcon },
      { key: 'config',    label: '因子配置', icon: SettingsIcon },
      { key: 'notes',     label: '用户笔记', icon: StickyNote2Icon },
    ],
  },
  {
    id: 'backtest',
    label: '策略实验室',
    icon: ScienceIcon,
    tabs: [
      { key: 'params',  label: '回测参数', icon: CalculateIcon },
      { key: 'history', label: '历史记录', icon: HistoryIcon },
      { key: 'notes',   label: '用户笔记', icon: StickyNote2Icon },
    ],
  },
  {
    id: 'risk',
    label: '风险仪表盘',
    icon: ShieldIcon,
    tabs: [
      { key: 'alerts', label: '风险预警', icon: WarningAmberIcon },
      { key: 'config', label: '风控配置', icon: SettingsIcon },
      { key: 'notes',  label: '用户笔记', icon: StickyNote2Icon },
    ],
  },
  {
    id: 'trades',
    label: '交易账本',
    icon: AccountBalanceWalletIcon,
    tabs: [
      { key: 'notes',  label: '交易备注', icon: EditNoteIcon },
      { key: 'export', label: '导出工具', icon: ImportExportIcon },
      { key: 'user',   label: '用户笔记', icon: StickyNote2Icon },
    ],
  },
  {
    id: 'finance',
    label: '财务看板',
    icon: AssessmentIcon,
    tabs: [
      { key: 'peer',   label: '对标分析', icon: CompareArrowsIcon },
      { key: 'export', label: '导出财报', icon: PictureAsPdfIcon },
      { key: 'notes',  label: '用户笔记', icon: StickyNote2Icon },
    ],
  },
];

// ════════════════════════════════════════════════════════════════════════
// Per-context panel bodies
// ════════════════════════════════════════════════════════════════════════

/** ① K线工具 — 指标叠加开关 / 副图槽位 / 周期快切 */
function KLineToolsTab() {
  const currentPeriod = useStockStore((s) => s.currentPeriod);
  const setCurrentPeriod = useStockStore((s) => s.setCurrentPeriod);
  const activeOverlay = useIndicatorStore((s) => s.activeOverlay);
  const activeIndependent = useIndicatorStore((s) => s.activeIndependent);
  const toggleIndicator = useIndicatorStore((s) => s.toggleIndicator);
  const resetIndicators = useIndicatorStore((s) => s.resetIndicators);

  return (
    <Box sx={{ p: 1.5, display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      <Box>
        <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, fontWeight: 500, mb: 0.75 }}>
          K线周期快切
        </Typography>
        <PeriodSelector currentPeriod={currentPeriod} onPeriodChange={(p) => setCurrentPeriod(p as KLinePeriod)} />
      </Box>

      <Divider sx={{ borderColor: COLORS.borderColor }} />

      <Box>
        <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, fontWeight: 500, mb: 0.5 }}>
          主图叠加指标
        </Typography>
        {activeOverlay.length === 0 ? (
          <Typography sx={{ fontSize: 10, color: COLORS.textMuted, fontStyle: 'italic' }}>
            暂未叠加指标
          </Typography>
        ) : (
          <Stack spacing={0.5}>
            {activeOverlay.map((id) => (
              <Box
                key={id}
                sx={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  px: 1,
                  py: 0.5,
                  border: `1px solid ${COLORS.borderColor}`,
                  borderRadius: 0.75,
                  bgcolor: COLORS.bgCard,
                }}
              >
                <Typography sx={{ fontSize: 11 }}>{id}</Typography>
                <Chip
                  label="移除"
                  size="small"
                  onClick={() => toggleIndicator(id, 'overlay')}
                  sx={{ height: 18, fontSize: 10, cursor: 'pointer' }}
                />
              </Box>
            ))}
          </Stack>
        )}
      </Box>

      <Box>
        <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, fontWeight: 500, mb: 0.5 }}>
          副图槽位
        </Typography>
        {activeIndependent.length === 0 ? (
          <Typography sx={{ fontSize: 10, color: COLORS.textMuted, fontStyle: 'italic' }}>
            暂未添加副图
          </Typography>
        ) : (
          <Stack spacing={0.5}>
            {activeIndependent.map((id) => (
              <Box
                key={id}
                sx={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  px: 1,
                  py: 0.5,
                  border: `1px solid ${COLORS.borderColor}`,
                  borderRadius: 0.75,
                  bgcolor: COLORS.bgCard,
                }}
              >
                <Typography sx={{ fontSize: 11 }}>{id}</Typography>
                <Chip
                  label="移除"
                  size="small"
                  onClick={() => toggleIndicator(id, 'independent')}
                  sx={{ height: 18, fontSize: 10, cursor: 'pointer' }}
                />
              </Box>
            ))}
          </Stack>
        )}
      </Box>

      <Button
        size="small"
        variant="outlined"
        onClick={resetIndicators}
        sx={{
          fontSize: 11,
          textTransform: 'none',
          borderColor: COLORS.borderColor,
          color: COLORS.textSecondary,
        }}
      >
        清除所有指标
      </Button>
    </Box>
  );
}

/** ② 因子配置 — 因子启用 / 叠加 / 预警开关 */
function FactorConfigTab() {
  return (
    <Box sx={{ p: 1.5, display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, fontWeight: 500 }}>
        因子中心快捷控制
      </Typography>
      <Box sx={{ p: 1, border: `1px dashed ${COLORS.borderColor}`, borderRadius: 1 }}>
        <Typography sx={{ fontSize: 11, color: COLORS.textMuted, lineHeight: 1.5 }}>
          因子启用 / 叠加 / 预警控制位于 K 线工作台左侧的"因子雷达"面板。
          切换"信号订阅"Tab 可配置参数（快慢线、倍数、阈值）与方向。
        </Typography>
      </Box>
      <Typography sx={{ fontSize: 10, color: COLORS.textMuted, mt: 0.5 }}>
        提示：因子配置完成后会自动触发预计算，结果会推送到实时信号队列。
      </Typography>
    </Box>
  );
}

/** 风控配置 — 包装 StopLossConfig 提供本地 state 和远端数据 */
function RiskConfigTab() {
  const { data: remote, isLoading } = useRiskConfig();
  const [local, setLocal] = useState<RiskConfig>(DEFAULT_RISK_CONFIG);

  useEffect(() => {
    if (remote) setLocal(remote);
  }, [remote]);

  if (isLoading) {
    return (
      <Box sx={{ p: 2, textAlign: 'center' }}>
        <Typography sx={{ fontSize: 11, color: COLORS.textMuted }}>加载风控配置...</Typography>
      </Box>
    );
  }

  return (
    <Box sx={{ p: 1.5, display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      <PresetSelector />
      <Divider sx={{ borderColor: COLORS.borderColor }} />
      <StopLossConfig
        config={local.stop_loss}
        onChange={(stop_loss) => setLocal((s) => ({ ...s, stop_loss }))}
      />
      <Divider sx={{ borderColor: COLORS.borderColor }} />
      <Box>
        <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, fontWeight: 500, mb: 0.75 }}>
          止盈比例: {local.take_profit.pct}%
        </Typography>
        <Slider
          value={local.take_profit.pct}
          onChange={(_, v) =>
            setLocal((s) => ({ ...s, take_profit: { ...s.take_profit, pct: v as number } }))
          }
          min={5}
          max={50}
          step={1}
          size="small"
          sx={{ color: COLORS.accentPrimary }}
        />
      </Box>
      <Box>
        <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, fontWeight: 500, mb: 0.75 }}>
          最大单股仓位: {local.position.max_single_position_pct}%
        </Typography>
        <Slider
          value={local.position.max_single_position_pct}
          onChange={(_, v) =>
            setLocal((s) => ({
              ...s,
              position: { ...s.position, max_single_position_pct: v as number },
            }))
          }
          min={5}
          max={50}
          step={1}
          size="small"
          sx={{ color: COLORS.accentPrimary }}
        />
      </Box>
    </Box>
  );
}

/** ③ 回测参数 */
function BacktestParamsTab() {
  return (
    <Box sx={{ p: 1.5, display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, fontWeight: 500 }}>
        回测参数配置
      </Typography>
      <TextField
        type="date"
        size="small"
        label="起始日期"
        defaultValue="2023-01-01"
        InputLabelProps={{ shrink: true, sx: { fontSize: 10 } }}
        sx={{ '& .MuiInputBase-input': { fontSize: 11, py: 0.5 } }}
      />
      <TextField
        type="date"
        size="small"
        label="结束日期"
        defaultValue={new Date().toISOString().slice(0, 10)}
        InputLabelProps={{ shrink: true, sx: { fontSize: 10 } }}
        sx={{ '& .MuiInputBase-input': { fontSize: 11, py: 0.5 } }}
      />
      <TextField
        type="number"
        size="small"
        label="初始资金"
        defaultValue={1000000}
        InputLabelProps={{ sx: { fontSize: 10 } }}
        sx={{ '& .MuiInputBase-input': { fontSize: 11, py: 0.5 } }}
      />
      <TextField
        type="number"
        size="small"
        label="手续费率"
        defaultValue={0.0003}
        inputProps={{ step: 0.0001 }}
        InputLabelProps={{ sx: { fontSize: 10 } }}
        sx={{ '& .MuiInputBase-input': { fontSize: 11, py: 0.5 } }}
      />
      <TextField
        type="number"
        size="small"
        label="印花税"
        defaultValue={0.001}
        inputProps={{ step: 0.0001 }}
        InputLabelProps={{ sx: { fontSize: 10 } }}
        sx={{ '& .MuiInputBase-input': { fontSize: 11, py: 0.5 } }}
      />
      <FormControlLabel
        control={<Switch size="small" defaultChecked />}
        label={<Typography sx={{ fontSize: 11 }}>启用动态滑点</Typography>}
        sx={{ ml: 0 }}
      />
      <Button
        variant="contained"
        size="small"
        sx={{
          fontSize: 11,
          textTransform: 'none',
          bgcolor: COLORS.accentPrimary,
          '&:hover': { bgcolor: `${COLORS.accentPrimary}dd` },
        }}
      >
        运行回测
      </Button>
    </Box>
  );
}

/** ④ 历史回测记录 */
function BacktestHistoryTab() {
  const { data: results = [], isLoading } = useBacktestResults();
  return (
    <Box sx={{ p: 1.5, display: 'flex', flexDirection: 'column', gap: 1 }}>
      <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, fontWeight: 500 }}>
        最近回测记录 ({results.length})
      </Typography>
      {isLoading ? (
        <LinearProgress sx={{ height: 2, borderRadius: 1 }} />
      ) : results.length === 0 ? (
        <Typography sx={{ fontSize: 10, color: COLORS.textMuted, fontStyle: 'italic' }}>
          暂无回测记录
        </Typography>
      ) : (
        <Stack spacing={0.5}>
          {results.slice(0, 10).map((r) => (
            <Box
              key={`${r.code}_${r.strategy}_${r.run_date}`}
              sx={{
                p: 0.75,
                border: `1px solid ${COLORS.borderColor}`,
                borderRadius: 0.75,
                bgcolor: COLORS.bgCard,
              }}
            >
              <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <Typography sx={{ fontSize: 11, fontWeight: 500 }}>
                  {r.name} · {r.strategy}
                </Typography>
                <Typography
                  sx={{
                    fontSize: 11,
                    fontWeight: 600,
                    color: r.total_return >= 0 ? COLORS.colorUp : COLORS.colorDown,
                  }}
                >
                  {r.total_return >= 0 ? '+' : ''}
                  {(r.total_return * 100).toFixed(2)}%
                </Typography>
              </Box>
              <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
                {r.run_date} · 夏普 {r.sharpe_ratio.toFixed(2)} · 胜率 {(r.win_rate * 100).toFixed(0)}%
              </Typography>
            </Box>
          ))}
        </Stack>
      )}
    </Box>
  );
}

/** ⑤ 风险预警 — 从 useRiskStore 读取活跃预警 */
function RiskAlertsTab() {
  const riskMarkers = useRiskStore((s) => s.riskMarkers);
  const removeRiskMarker = useRiskStore((s) => s.removeRiskMarker);
  const clearRiskMarkers = useRiskStore((s) => s.clearRiskMarkers);
  const currentStock = useStockStore((s) => s.currentStock);
  const setCurrentStock = useStockStore((s) => s.setCurrentStock);
  const setCurrentPage = useAppStore((s) => s.setCurrentPage);

  // Mute local state (UI-only; no persistence)
  const [muted, setMuted] = useState(false);

  const handleLocate = useCallback(
    (_marker: RiskMarker) => {
      // RiskMarker 自身不含 code，使用当前选中的股票即可
      if (currentStock) setCurrentStock(currentStock);
      setCurrentPage('indicators');
    },
    [currentStock, setCurrentStock, setCurrentPage],
  );

  // Critical = stop_loss / drawdown 类别
  const isCritical = (kind: RiskMarkerKind) =>
    kind === 'stop_loss' || kind === 'drawdown';

  return (
    <Box sx={{ p: 1.5, display: 'flex', flexDirection: 'column', gap: 1 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, fontWeight: 500 }}>
          活跃预警 ({riskMarkers.length})
        </Typography>
        <Stack direction="row" spacing={0.5}>
          <Button
            size="small"
            onClick={() => setMuted((v) => !v)}
            sx={{
              fontSize: 10,
              textTransform: 'none',
              minWidth: 0,
              px: 0.75,
              color: muted ? COLORS.textMuted : COLORS.accentPrimary,
            }}
          >
            {muted ? '恢复' : '静音30分'}
          </Button>
          {riskMarkers.length > 0 && (
            <Button
              size="small"
              onClick={clearRiskMarkers}
              sx={{
                fontSize: 10,
                textTransform: 'none',
                minWidth: 0,
                px: 0.75,
                color: COLORS.textMuted,
              }}
            >
              全部已读
            </Button>
          )}
        </Stack>
      </Box>

      {muted ? (
        <Box sx={{ p: 1, borderRadius: 1, bgcolor: COLORS.bgCard, textAlign: 'center' }}>
          <Typography sx={{ fontSize: 11, color: COLORS.textMuted }}>
            预警已静音 30 分钟
          </Typography>
        </Box>
      ) : riskMarkers.length === 0 ? (
        <Box sx={{ p: 2, textAlign: 'center' }}>
          <Typography sx={{ fontSize: 11, color: COLORS.textMuted }}>
            暂无活跃风险预警
          </Typography>
          <Typography sx={{ fontSize: 10, color: COLORS.textMuted, mt: 0.5 }}>
            风控规则触发后会显示在此处
          </Typography>
        </Box>
      ) : (
        <Stack spacing={0.5}>
          {riskMarkers.map((m) => {
            const critical = isCritical(m.kind);
            return (
              <Box
                key={m.id}
                sx={{
                  p: 1,
                  borderRadius: 0.75,
                  border: `1px solid ${critical ? COLORS.colorDown : COLORS.borderColor}`,
                  bgcolor: critical ? `${COLORS.colorDown}10` : COLORS.bgCard,
                }}
              >
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, mb: 0.5 }}>
                  <Box
                    sx={{
                      width: 6,
                      height: 6,
                      borderRadius: '50%',
                      bgcolor: critical ? COLORS.colorDown : COLORS.colorUp,
                      flexShrink: 0,
                    }}
                  />
                  <Typography sx={{ fontSize: 11, fontWeight: 600, flex: 1 }}>
                    {m.kind}
                  </Typography>
                  <Typography sx={{ fontSize: 10, color: COLORS.textMuted, fontFamily: 'monospace' }}>
                    {m.time_key}
                  </Typography>
                </Box>
                <Typography sx={{ fontSize: 10, color: COLORS.textSecondary }}>
                  {m.text}
                </Typography>
                <Box sx={{ display: 'flex', gap: 0.5, mt: 0.5 }}>
                  <Button
                    size="small"
                    onClick={() => handleLocate(m)}
                    sx={{ fontSize: 10, minWidth: 0, px: 0.75, textTransform: 'none' }}
                  >
                    查看K线
                  </Button>
                  <Button
                    size="small"
                    onClick={() => removeRiskMarker(m.id)}
                    sx={{
                      fontSize: 10,
                      minWidth: 0,
                      px: 0.75,
                      textTransform: 'none',
                      color: COLORS.textMuted,
                    }}
                  >
                    已读
                  </Button>
                </Box>
              </Box>
            );
          })}
        </Stack>
      )}
    </Box>
  );
}

/** ⑥ 交易备注 — 模板快速插入 */
const TRADE_NOTE_TEMPLATES = [
  { label: '突破买入', text: '突破压力位 {price}，成交量放大，短期看涨。' },
  { label: '止损离场', text: '触发止损位 {price}，控制下行风险。' },
  { label: '波段持有', text: '进入上升通道，波段操作目标价 {target}。' },
  { label: '观望等待', text: '量价背离，暂不操作，等待方向确认。' },
];

function TradeNotesTab() {
  const currentStock = useStockStore((s) => s.currentStock);
  const [text, setText] = useState('');

  const insertTemplate = useCallback(
    (tpl: string) => {
      setText((prev) => (prev ? `${prev}\n${tpl.replace('{price}', '—').replace('{target}', '—')}` : tpl.replace('{price}', '—').replace('{target}', '—')));
    },
    [],
  );

  return (
    <Box sx={{ p: 1.5, display: 'flex', flexDirection: 'column', gap: 1 }}>
      <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, fontWeight: 500 }}>
        当前交易备注 {currentStock ? `· ${currentStock}` : ''}
      </Typography>
      <TextField
        multiline
        rows={6}
        size="small"
        placeholder="记录交易决策逻辑、原因、目标价、止损位..."
        value={text}
        onChange={(e) => setText(e.target.value)}
        sx={{
          '& .MuiOutlinedInput-root': {
            fontSize: 11,
            color: COLORS.textPrimary,
            bgcolor: COLORS.bgCard,
            '& fieldset': { borderColor: COLORS.borderColor },
          },
        }}
      />
      <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
        快速模板
      </Typography>
      <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.5 }}>
        {TRADE_NOTE_TEMPLATES.map((tpl) => (
          <Chip
            key={tpl.label}
            label={tpl.label}
            size="small"
            onClick={() => insertTemplate(tpl.text)}
            sx={{
              height: 22,
              fontSize: 10,
              bgcolor: COLORS.bgCard,
              border: `1px solid ${COLORS.borderColor}`,
              cursor: 'pointer',
              '&:hover': { bgcolor: `${COLORS.accentPrimary}20`, borderColor: COLORS.accentPrimary },
            }}
          />
        ))}
      </Box>
      <Button
        size="small"
        variant="contained"
        onClick={() => {
          // 保存到 NoteStore 简化实现
          setText('');
        }}
        sx={{
          fontSize: 11,
          textTransform: 'none',
          bgcolor: COLORS.accentPrimary,
          '&:hover': { bgcolor: `${COLORS.accentPrimary}dd` },
        }}
      >
        保存备注
      </Button>
    </Box>
  );
}

/** ⑦ 交易导出工具 */
function TradeExportTab() {
  const [formats, setFormats] = useState({ csv: true, excel: false, pdf: false });
  const [scopes, setScopes] = useState({ flow: true, holdings: true, byStock: true, monthly: true });
  const [startDate, setStartDate] = useState('2025-01-01');
  const [endDate, setEndDate] = useState(new Date().toISOString().slice(0, 10));

  return (
    <Box sx={{ p: 1.5, display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      <Box>
        <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, fontWeight: 500, mb: 0.5 }}>
          导出格式
        </Typography>
        <Stack>
          {(['csv', 'excel', 'pdf'] as const).map((k) => (
            <FormControlLabel
              key={k}
              control={
                <Checkbox
                  size="small"
                  checked={formats[k]}
                  onChange={(_, v) => setFormats((s) => ({ ...s, [k]: v }))}
                  sx={{ p: 0.5, '& .MuiSvgIcon-root': { fontSize: 14 } }}
                />
              }
              label={
                <Typography sx={{ fontSize: 11 }}>
                  {k === 'csv' ? 'CSV' : k === 'excel' ? 'Excel' : 'PDF 报告'}
                </Typography>
              }
            />
          ))}
        </Stack>
      </Box>

      <Divider sx={{ borderColor: COLORS.borderColor }} />

      <Box>
        <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, fontWeight: 500, mb: 0.5 }}>
          导出范围
        </Typography>
        <Stack>
          {([
            ['flow', '交易流水'],
            ['holdings', '持仓明细'],
            ['byStock', '按股统计'],
            ['monthly', '月度盈亏'],
          ] as const).map(([k, label]) => (
            <FormControlLabel
              key={k}
              control={
                <Checkbox
                  size="small"
                  checked={scopes[k]}
                  onChange={(_, v) => setScopes((s) => ({ ...s, [k]: v }))}
                  sx={{ p: 0.5, '& .MuiSvgIcon-root': { fontSize: 14 } }}
                />
              }
              label={<Typography sx={{ fontSize: 11 }}>{label}</Typography>}
            />
          ))}
        </Stack>
      </Box>

      <Box sx={{ display: 'flex', gap: 0.75 }}>
        <TextField
          type="date"
          size="small"
          label="开始"
          value={startDate}
          onChange={(e) => setStartDate(e.target.value)}
          InputLabelProps={{ shrink: true, sx: { fontSize: 10 } }}
          sx={{ flex: 1, '& .MuiInputBase-input': { fontSize: 11, py: 0.5 } }}
        />
        <TextField
          type="date"
          size="small"
          label="结束"
          value={endDate}
          onChange={(e) => setEndDate(e.target.value)}
          InputLabelProps={{ shrink: true, sx: { fontSize: 10 } }}
          sx={{ flex: 1, '& .MuiInputBase-input': { fontSize: 11, py: 0.5 } }}
        />
      </Box>

      <Box sx={{ display: 'flex', gap: 0.75 }}>
        <Button
          size="small"
          variant="outlined"
          sx={{
            flex: 1,
            fontSize: 11,
            textTransform: 'none',
            borderColor: COLORS.borderColor,
            color: COLORS.textSecondary,
          }}
        >
          预览
        </Button>
        <Button
          size="small"
          variant="contained"
          startIcon={<DownloadIcon sx={{ fontSize: 14 }} />}
          sx={{
            flex: 2,
            fontSize: 11,
            textTransform: 'none',
            bgcolor: COLORS.accentPrimary,
            '&:hover': { bgcolor: `${COLORS.accentPrimary}dd` },
          }}
        >
          导出
        </Button>
      </Box>
    </Box>
  );
}

/** ⑧ 对标分析 */
const DEFAULT_PEERS = [
  { code: 'SZ.002475', name: '立讯精密', enabled: true },
  { code: 'SZ.002241', name: '歌尔股份', enabled: true },
  { code: 'SZ.300433', name: '蓝思科技', enabled: false },
  { code: 'SZ.002600', name: '领益智造', enabled: false },
];

function FinancePeerTab() {
  const [peers, setPeers] = useState(DEFAULT_PEERS);
  const [metrics, setMetrics] = useState({ pe: true, pb: true, roe: true, gpm: true, npg: true });

  const togglePeer = (idx: number) => {
    setPeers((arr) => arr.map((p, i) => (i === idx ? { ...p, enabled: !p.enabled } : p)));
  };

  return (
    <Box sx={{ p: 1.5, display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      <Box>
        <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, fontWeight: 500, mb: 0.5 }}>
          对标股票池
        </Typography>
        <Stack>
          {peers.map((p, idx) => (
            <FormControlLabel
              key={p.code}
              control={
                <Checkbox
                  size="small"
                  checked={p.enabled}
                  onChange={() => togglePeer(idx)}
                  sx={{ p: 0.5, '& .MuiSvgIcon-root': { fontSize: 14 } }}
                />
              }
              label={
                <Typography sx={{ fontSize: 11, fontFamily: 'monospace' }}>
                  {p.name} {p.code}
                </Typography>
              }
            />
          ))}
        </Stack>
        <Button
          size="small"
          sx={{
            fontSize: 10,
            textTransform: 'none',
            color: COLORS.accentPrimary,
            minWidth: 0,
            px: 0.5,
          }}
        >
          + 添加自定义对标
        </Button>
      </Box>

      <Divider sx={{ borderColor: COLORS.borderColor }} />

      <Box>
        <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, fontWeight: 500, mb: 0.5 }}>
          对标指标
        </Typography>
        <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.25 }}>
          {([
            ['pe', 'PE'],
            ['pb', 'PB'],
            ['roe', 'ROE'],
            ['gpm', '毛利率'],
            ['npg', '净利润增速'],
          ] as const).map(([k, label]) => (
            <Chip
              key={k}
              label={label}
              size="small"
              onClick={() => setMetrics((m) => ({ ...m, [k]: !m[k] }))}
              sx={{
                height: 22,
                fontSize: 10,
                bgcolor: metrics[k] ? `${COLORS.accentPrimary}20` : COLORS.bgCard,
                color: metrics[k] ? COLORS.accentPrimary : COLORS.textMuted,
                border: `1px solid ${metrics[k] ? COLORS.accentPrimary : COLORS.borderColor}`,
                cursor: 'pointer',
              }}
            />
          ))}
        </Box>
      </Box>

      <Button
        size="small"
        variant="contained"
        sx={{
          fontSize: 11,
          textTransform: 'none',
          bgcolor: COLORS.accentPrimary,
          '&:hover': { bgcolor: `${COLORS.accentPrimary}dd` },
        }}
      >
        刷新对标数据
      </Button>
    </Box>
  );
}

/** ⑨ 财报导出 */
function FinanceExportTab() {
  const [sections, setSections] = useState({ metrics: true, dupont: true, peer: true });
  const [periods, setPeriods] = useState({ y2024: true, y2023: false, y2022: false });
  const [format, setFormat] = useState<'pdf' | 'excel' | 'csv'>('pdf');

  return (
    <Box sx={{ p: 1.5, display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      <Box>
        <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, fontWeight: 500, mb: 0.5 }}>
          报告内容
        </Typography>
        <Stack>
          {([
            ['metrics', '财务指标摘要'],
            ['dupont', '杜邦分析'],
            ['peer', '同业对标表'],
          ] as const).map(([k, label]) => (
            <FormControlLabel
              key={k}
              control={
                <Checkbox
                  size="small"
                  checked={sections[k]}
                  onChange={(_, v) => setSections((s) => ({ ...s, [k]: v }))}
                  sx={{ p: 0.5, '& .MuiSvgIcon-root': { fontSize: 14 } }}
                />
              }
              label={<Typography sx={{ fontSize: 11 }}>{label}</Typography>}
            />
          ))}
        </Stack>
      </Box>

      <Box>
        <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, fontWeight: 500, mb: 0.5 }}>
          报告期
        </Typography>
        <Stack>
          {([
            ['y2024', '2024 年报'],
            ['y2023', '2023 年报'],
            ['y2022', '2022 年报'],
          ] as const).map(([k, label]) => (
            <FormControlLabel
              key={k}
              control={
                <Checkbox
                  size="small"
                  checked={periods[k]}
                  onChange={(_, v) => setPeriods((s) => ({ ...s, [k]: v }))}
                  sx={{ p: 0.5, '& .MuiSvgIcon-root': { fontSize: 14 } }}
                />
              }
              label={<Typography sx={{ fontSize: 11 }}>{label}</Typography>}
            />
          ))}
        </Stack>
      </Box>

      <FormControl size="small">
        <InputLabel sx={{ fontSize: 11 }}>格式</InputLabel>
        <Select
          value={format}
          label="格式"
          onChange={(e) => setFormat(e.target.value as 'pdf' | 'excel' | 'csv')}
          sx={{ fontSize: 11, '& .MuiSelect-select': { py: 0.75 } }}
        >
          <MenuItem value="pdf" sx={{ fontSize: 11 }}>PDF</MenuItem>
          <MenuItem value="excel" sx={{ fontSize: 11 }}>Excel</MenuItem>
          <MenuItem value="csv" sx={{ fontSize: 11 }}>CSV</MenuItem>
        </Select>
      </FormControl>

      <Button
        size="small"
        variant="contained"
        startIcon={<DownloadIcon sx={{ fontSize: 14 }} />}
        sx={{
          fontSize: 11,
          textTransform: 'none',
          bgcolor: COLORS.accentPrimary,
          '&:hover': { bgcolor: `${COLORS.accentPrimary}dd` },
        }}
      >
        导出财报报告
      </Button>
    </Box>
  );
}

// ════════════════════════════════════════════════════════════════════════
// Main RightPanelContent
// ════════════════════════════════════════════════════════════════════════

/** Per-module current tab key (keyed by module id) */
type TabState = Record<ModuleId, string>;

const DEFAULT_TAB_STATE: TabState = {
  indicators: 'tools',
  'factor-hub': 'subscribe',
  backtest: 'params',
  risk: 'alerts',
  trades: 'notes',
  finance: 'peer',
};

export default function RightPanelContent() {
  const currentPage = useAppStore((s) => s.currentPage);
  const [collapsed, setCollapsed] = useState(false);
  const [tabState, setTabState] = useState<TabState>(DEFAULT_TAB_STATE);

  // Resolve current module meta (fallback to indicators for unknown ids)
  const moduleMeta = MODULES.find((m) => m.id === currentPage) ?? MODULES[0];
  const activeTab = tabState[moduleMeta.id];

  const handleTabChange = useCallback(
    (_: unknown, v: string) => {
      setTabState((s) => ({ ...s, [moduleMeta.id]: v }));
    },
    [moduleMeta.id],
  );

  // ── Collapsed state: vertical icon strip ─────────────────────────────
  if (collapsed) {
    return (
      <Box
        component="aside"
        sx={{
          width: 48,
          minWidth: 48,
          bgcolor: 'background.paper',
          borderLeft: `1px solid ${COLORS.borderColor}`,
          display: 'flex',
          flexDirection: 'column',
          flexShrink: 0,
          transition: 'width 0.2s ease, min-width 0.2s ease',
        }}
      >
        <Box
          sx={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            py: 0.75,
            borderBottom: `1px solid ${COLORS.borderColor}`,
          }}
        >
          <Tooltip title="展开面板" placement="left">
            <IconButton
              size="small"
              onClick={() => setCollapsed(false)}
              sx={{ color: COLORS.textSecondary }}
            >
              <ChevronLeftIcon fontSize="small" />
            </IconButton>
          </Tooltip>
        </Box>
        <Box sx={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 0.5, pt: 1 }}>
          {moduleMeta.tabs.map((t) => {
            const TabIcon = t.icon;
            const isActive = activeTab === t.key;
            return (
              <Tooltip key={t.key} title={t.label} placement="left">
                <IconButton
                  size="small"
                  onClick={() => {
                    setCollapsed(false);
                    handleTabChange(null, t.key);
                  }}
                  sx={{
                    color: isActive ? COLORS.accentPrimary : COLORS.textSecondary,
                    bgcolor: isActive ? `${COLORS.accentPrimary}15` : 'transparent',
                    borderRadius: 1,
                    '&:hover': { bgcolor: `${COLORS.accentPrimary}15` },
                  }}
                >
                  <TabIcon sx={{ fontSize: 16 }} />
                </IconButton>
              </Tooltip>
            );
          })}
        </Box>
      </Box>
    );
  }

  // ── Expanded state: header + tabs + content ───────────────────────────
  const ModuleIcon = moduleMeta.icon;

  return (
    <Box
      component="aside"
      sx={{
        width: LAYOUT.rightPanelWidth,
        minWidth: LAYOUT.rightPanelWidth,
        bgcolor: 'background.paper',
        borderLeft: `1px solid ${COLORS.borderColor}`,
        display: 'flex',
        flexDirection: 'column',
        flexShrink: 0,
        overflow: 'hidden',
        transition: 'width 0.2s ease, min-width 0.2s ease',
      }}
    >
      {/* Module context header */}
      <Box
        sx={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          px: 1.5,
          py: 0.75,
          borderBottom: `1px solid ${COLORS.borderColor}`,
          bgcolor: COLORS.bgSecondary,
          minHeight: 36,
          flexShrink: 0,
        }}
      >
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, minWidth: 0 }}>
          <ModuleIcon sx={{ fontSize: 14, color: COLORS.accentPrimary }} />
          <Typography
            sx={{
              fontSize: 13,
              fontWeight: 600,
              color: COLORS.textPrimary,
              whiteSpace: 'nowrap',
              overflow: 'hidden',
              textOverflow: 'ellipsis',
            }}
          >
            {moduleMeta.label}
          </Typography>
        </Box>
        <Tooltip title="折叠面板" placement="bottom">
          <IconButton
            size="small"
            onClick={() => setCollapsed(true)}
            sx={{ color: COLORS.textSecondary, p: 0.25 }}
          >
            <ChevronRightIcon fontSize="small" />
          </IconButton>
        </Tooltip>
      </Box>

      {/* Tab bar */}
      <Tabs
        value={activeTab}
        onChange={handleTabChange}
        variant="scrollable"
        scrollButtons={false}
        sx={{
          minHeight: 32,
          borderBottom: `1px solid ${COLORS.borderColor}`,
          bgcolor: COLORS.bgSecondary,
          flexShrink: 0,
          '& .MuiTab-root': {
            minHeight: 32,
            py: 0.25,
            px: 1,
            minWidth: 0,
            fontSize: 11,
            textTransform: 'none',
          },
          '& .MuiTabs-indicator': { backgroundColor: COLORS.accentPrimary, height: 2 },
        }}
      >
        {moduleMeta.tabs.map((t) => (
          <Tab key={t.key} value={t.key} label={t.label} />
        ))}
      </Tabs>

      {/* Tab content area */}
      <Box sx={{ flex: 1, overflow: 'auto', minHeight: 0 }}>
        {renderTabBody(moduleMeta.id, activeTab)}
      </Box>
    </Box>
  );
}

/**
 * Render the tab body for the given (module, tab) pair.
 * Centralized so the main component stays compact.
 */
function renderTabBody(moduleId: ModuleId, tabKey: string): React.ReactNode {
  // ── indicators ─────────────────────────────────────────────────────
  if (moduleId === 'indicators') {
    if (tabKey === 'tools') return <KLineToolsTab />;
    if (tabKey === 'signals') return <SignalAlertPanel />;
    if (tabKey === 'fetch') return <DataFetchPanel />;
  }
  // ── factor-hub ─────────────────────────────────────────────────────
  if (moduleId === 'factor-hub') {
    if (tabKey === 'subscribe') return <SignalSubscriptionPanel />;
    if (tabKey === 'config') return <FactorConfigTab />;
    if (tabKey === 'notes') return <NotesPanel />;
  }
  // ── backtest ───────────────────────────────────────────────────────
  if (moduleId === 'backtest') {
    if (tabKey === 'params') return <BacktestParamsTab />;
    if (tabKey === 'history') return <BacktestHistoryTab />;
    if (tabKey === 'notes') return <NotesPanel />;
  }
  // ── risk ───────────────────────────────────────────────────────────
  if (moduleId === 'risk') {
    if (tabKey === 'alerts') return <RiskAlertsTab />;
    if (tabKey === 'config') return <RiskConfigTab />;
    if (tabKey === 'notes') return <NotesPanel />;
  }
  // ── trades ─────────────────────────────────────────────────────────
  if (moduleId === 'trades') {
    if (tabKey === 'notes') return <TradeNotesTab />;
    if (tabKey === 'export') return <TradeExportTab />;
    if (tabKey === 'user') return <NotesPanel />;
  }
  // ── finance ────────────────────────────────────────────────────────
  if (moduleId === 'finance') {
    if (tabKey === 'peer') return <FinancePeerTab />;
    if (tabKey === 'export') return <FinanceExportTab />;
    if (tabKey === 'notes') return <NotesPanel />;
  }
  return null;
}
