/**
 * FactorSummaryPanel - 因子展示面板（消费端 UI 模块 ④）
 *
 * 设计目标（对齐 因子系统-消费端UI设计规范.md §5）：
 * - 位置：K线图左侧固定面板（280px），与K线图并排
 * - 数据源：event_evaluation + event_log 表
 * - 展示当前股票+当前K线类型下所有因子的统计摘要
 * - 每行：名称 + 触发次数 + 胜率 + 实时情况
 * - 与K线类型联动：日线全量，分钟线降维
 * - 勾选 → 控制 K线图 markers 叠加
 * - 点击胜率 → 打开事件追溯弹窗
 */

import { useEffect, useMemo, useState } from 'react';
import {
  Box,
  Typography,
  Checkbox,
  TextField,
  InputAdornment,
  Stack,
  Chip,
  Collapse,
  IconButton,
  Tooltip,
  CircularProgress,
  Alert,
  Button,
} from '@mui/material';
import SearchIcon from '@mui/icons-material/Search';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import RefreshIcon from '@mui/icons-material/Refresh';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import TrendingFlatIcon from '@mui/icons-material/TrendingFlat';
import TrendingDownIcon from '@mui/icons-material/TrendingDown';
import FlashOnIcon from '@mui/icons-material/FlashOn';
import { COLORS } from '@/config/constants';
import { useStockStore } from '@/stores/useStockStore';
import { useEventStore } from '@/stores/useEventStore';
import {
  useGetEvaluationApiEventsEvaluationGet,
  useListPresetsApiEventsPresetsGet,
  useApplyPresetApiEventsApplyPresetPost,
} from '@/api/generated';
import {
  unwrap,
  buildEvaluationMatrix,
  type ListEvaluationsResponse,
  type ListPresetsResponse,
  type ApplyPresetResponse,
} from '@/lib/transforms/event';
import type {
  EvaluationMatrix,
  EvaluationMatrixCell,
  EvaluationSortBy,
} from '@/types/evaluation';
import type { EventFeatureId, FactorEvent, KlineType } from '@/types/event';

const FEATURE_NAME_ZH: Record<EventFeatureId, string> = {
  ma_cross: '均线交叉',
  ma_align: '均线排列',
  volume_spike: '放量',
  consecutive: '连续阳/阴',
  gap: '跳空',
  rsi_extreme: 'RSI阈值',
  macd_cross: 'MACD交叉',
  kdj_cross: 'KDJ交叉',
  limit_move: '涨跌停',
  boll_break: '布林突破',
  ma_penetrate_3: '一阳穿三线',
  breakout_high: '突破N日新高',
};

const SUBTYPE_NAME_ZH: Record<string, string> = {
  golden_cross: '金叉',
  death_cross: '死叉',
  bullish_align: '多头排列',
  bearish_align: '空头排列',
  n_bull_3: '3连阳',
  n_bull_5: '5连阳',
  n_bear_3: '3连阴',
  n_bear_5: '5连阴',
  up_gap: '跳空向上',
  down_gap: '跳空向下',
  oversold: '超卖',
  overbought: '超买',
  macd_golden: 'MACD金叉',
  macd_death: 'MACD死叉',
  kdj_golden: 'KDJ金叉',
  kdj_death: 'KDJ死叉',
  limit_up: '涨停',
  limit_down: '跌停',
  upper_break: '上轨突破',
  lower_break: '下轨突破',
  'mild_1.5x': '1.5x放量',
  moderate_2x: '2x放量',
  spike_3x: '3x放量',
  extreme_5x: '5x放量',
};

const CATEGORIES: Array<{ id: string; label: string; features: EventFeatureId[] }> = [
  { id: 'ma', label: '均线类', features: ['ma_cross', 'ma_align'] },
  { id: 'momentum', label: '动量/趋势', features: ['macd_cross', 'kdj_cross', 'rsi_extreme'] },
  { id: 'volume', label: '成交量', features: ['volume_spike', 'consecutive'] },
  { id: 'pattern', label: '形态', features: ['gap', 'limit_move', 'boll_break'] },
];

/** 分钟线（>=1分钟）下展示的轻量因子（设计规范 §5.4） */
const MINUTE_LIGHTWEIGHT_FEATURES: EventFeatureId[] = [
  'ma_cross', 'ma_align', 'macd_cross', 'kdj_cross', 'rsi_extreme', 'consecutive',
];

/** 默认持有期（日线：5日胜率） */
const DEFAULT_HOLD_PERIOD = 5;

interface FactorRow {
  feature_id: EventFeatureId;
  sub_type: string;
  display_name: string;
  cell: EvaluationMatrixCell | null;
  recent_event: FactorEvent | null;
  enabled: boolean;
}

interface FactorSummaryPanelProps {
  /** 窗口宽度（默认 280） */
  width?: number;
}

export default function FactorSummaryPanel({ width = 280 }: FactorSummaryPanelProps) {
  const currentStock = useStockStore((s) => s.currentStock);
  const currentStockInfo = useStockStore((s) => s.currentStockInfo);
  const currentKlineType = useStockStore((s) => s.currentKlineType);
  const currentCode = currentStockInfo?.code || currentStock || '';

  // 因子展示 store (轻量：直接用 useEventStore 的事件 + 拉评测)
  const events = useEventStore((s) => s.events);
  const overlayEnabled = useEventStore((s) => s.overlayEnabled);
  const toggleOverlay = useEventStore((s) => s.toggleOverlay);
  const setAllOverlayEnabled = useEventStore((s) => s.setAllOverlayEnabled);
  const focusEvent = useEventStore((s) => s.focusEvent);

  const [matrix, setMatrix] = useState<EvaluationMatrix | null>(null);
  const [search, setSearch] = useState('');
  const [expanded, setExpanded] = useState<Record<string, boolean>>({
    ma: true,
    momentum: true,
    volume: true,
    pattern: true,
  });
  const [sortBy, setSortBy] = useState<EvaluationSortBy>('win_rate');
  const [refreshTick, setRefreshTick] = useState(0);

  // K线类型联动：分钟线下隐藏重因子
  const isMinute = useMemo(() => {
    if (!currentKlineType) return false;
    return ['K_1M', 'K_5M', 'K_15M', 'K_30M'].includes(currentKlineType);
  }, [currentKlineType]);

  // 用 React Query 并行拉所有 feature 的评测（orval hook）
  // 方式：手动维护 queries 数组并并行触发（避免动态 hook）
  const allFeatureIds = useMemo<EventFeatureId[]>(
    () => CATEGORIES.flatMap((c) => c.features),
    [],
  );

  const evaluationQueries = useFeatureEvaluations(
    currentCode,
    currentKlineType as KlineType,
    allFeatureIds,
  );

  useEffect(() => {
    if (!currentCode) {
      setMatrix(null);
      return;
    }
    const responses: ListEvaluationsResponse[] = [];
    let pending = 0;
    for (const q of evaluationQueries) {
      if (q.isLoading) pending++;
      if (q.isSuccess && q.data) {
        responses.push(q.data);
      }
    }
    if (pending > 0) return;

    if (responses.length === 0) {
      // 全部失败时，给空 matrix
      setMatrix({
        code: currentCode,
        kline_type: currentKlineType as never,
        hold_periods: [5, 10, 20, 60],
        rows: [],
      });
      return;
    }

    const next = buildEvaluationMatrix(
      currentCode,
      currentKlineType as KlineType,
      responses,
      sortBy,
      DEFAULT_HOLD_PERIOD,
    );
    setMatrix(next);
  }, [evaluationQueries, currentCode, currentKlineType, sortBy, refreshTick]);

  const isLoading = evaluationQueries.some((q) => q.isLoading);
  const errorMsg = evaluationQueries
    .map((q) => (q.isError ? (q.error as Error)?.message : null))
    .filter(Boolean)
    .join('; ');

  const handleRefresh = () => {
    setRefreshTick((n) => n + 1);
  };

  // 实时情况：从 events 中取每个 (feature_id, sub_type) 的最新一条
  const latestByFeature = useMemo(() => {
    const map: Record<string, FactorEvent> = {};
    for (const ev of events) {
      const key = `${ev.feature_id}::${ev.sub_type}`;
      if (!map[key] || ev.time_key > map[key].time_key) {
        map[key] = ev;
      }
    }
    return map;
  }, [events]);

  // 过滤+搜索
  const filteredRows = useMemo(() => {
    if (!matrix) return [] as FactorRow[];
    return matrix.rows
      .filter((r) => {
        // 分钟线下只展示轻量因子
        if (isMinute && !MINUTE_LIGHTWEIGHT_FEATURES.includes(r.feature_id)) {
          return false;
        }
        if (search) {
          const q = search.toLowerCase();
          const fname = FEATURE_NAME_ZH[r.feature_id] || r.feature_id;
          if (
            !r.sub_type.toLowerCase().includes(q) &&
            !r.name_zh.toLowerCase().includes(q) &&
            !fname.toLowerCase().includes(q)
          ) {
            return false;
          }
        }
        return true;
      })
      .map<FactorRow>((r) => {
        const key = `${r.feature_id}::${r.sub_type}`;
        const cell = r.cells.find((c) => c.hold_period === DEFAULT_HOLD_PERIOD) || null;
        return {
          feature_id: r.feature_id,
          sub_type: r.sub_type,
          display_name: `${FEATURE_NAME_ZH[r.feature_id] || r.feature_id}·${r.name_zh}`,
          cell,
          recent_event: latestByFeature[key] || null,
          enabled: overlayEnabled[r.feature_id] ?? true,
        };
      });
  }, [matrix, search, isMinute, latestByFeature, overlayEnabled]);

  // 分组
  const grouped = useMemo(() => {
    const g: Record<string, FactorRow[]> = {};
    for (const cat of CATEGORIES) {
      g[cat.id] = filteredRows.filter((r) => cat.features.includes(r.feature_id));
    }
    return g;
  }, [filteredRows]);

  const handleWinRateClick = (row: FactorRow) => {
    if (row.recent_event) {
      focusEvent(row.recent_event);
    }
  };

  if (!currentCode) {
    return (
      <Box
        sx={{
          width,
          flexShrink: 0,
          borderRight: `1px solid ${COLORS.borderColor}`,
          bgcolor: COLORS.bgPaper,
          p: 2,
        }}
      >
        <Typography sx={{ fontSize: 12, color: COLORS.textMuted, textAlign: 'center', py: 4 }}>
          请先选择股票
        </Typography>
      </Box>
    );
  }

  return (
    <Box
      sx={{
        width,
        flexShrink: 0,
        borderRight: `1px solid ${COLORS.borderColor}`,
        bgcolor: COLORS.bgPaper,
        display: 'flex',
        flexDirection: 'column',
        height: '100%',
      }}
    >
      {/* 标题栏 */}
      <Box
        sx={{
          px: 1.5,
          py: 1,
          borderBottom: `1px solid ${COLORS.borderColor}`,
        }}
      >
        <Stack direction="row" alignItems="center" justifyContent="space-between">
          <Box>
            <Typography sx={{ fontSize: 13, fontWeight: 600, color: COLORS.textPrimary }}>
              因子展示
            </Typography>
            <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
              {currentStockInfo?.name || currentCode} · {currentKlineType}
            </Typography>
          </Box>
          <Stack direction="row" spacing={0.5}>
            <Tooltip title="全部显示">
              <IconButton
                size="small"
                onClick={() => setAllOverlayEnabled(true)}
                sx={{ color: COLORS.textSecondary }}
              >
                <Checkbox
                  size="small"
                  checked={Object.values(overlayEnabled).every(Boolean)}
                  indeterminate={Object.values(overlayEnabled).some(Boolean) && !Object.values(overlayEnabled).every(Boolean)}
                  sx={{ p: 0, color: COLORS.textSecondary, '&.Mui-checked': { color: COLORS.accentPrimary } }}
                />
              </IconButton>
            </Tooltip>
            <Tooltip title="刷新">
              <IconButton
                size="small"
                onClick={handleRefresh}
                sx={{ color: COLORS.textSecondary }}
                disabled={isLoading}
              >
                {isLoading ? <CircularProgress size={12} /> : <RefreshIcon sx={{ fontSize: 14 }} />}
              </IconButton>
            </Tooltip>
          </Stack>
        </Stack>

        {/* 搜索框 */}
        <TextField
          size="small"
          fullWidth
          placeholder="搜索因子..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          sx={{
            mt: 1,
            '& .MuiOutlinedInput-root': { fontSize: 11, height: 28 },
            '& .MuiOutlinedInput-input': { padding: '4px 6px' },
          }}
          InputProps={{
            startAdornment: (
              <InputAdornment position="start">
                <SearchIcon sx={{ fontSize: 12, color: COLORS.textMuted }} />
              </InputAdornment>
            ),
          }}
        />

        {/* 排序 */}
        <Stack direction="row" spacing={0.5} sx={{ mt: 1 }}>
          {[
            { value: 'win_rate' as const, label: '胜率' },
            { value: 'sample_size' as const, label: '事件数' },
            { value: 'avg_return' as const, label: '均收益' },
          ].map((s) => (
            <Chip
              key={s.value}
              label={s.label}
              size="small"
              variant={sortBy === s.value ? 'filled' : 'outlined'}
              onClick={() => setSortBy(s.value)}
              sx={{
                fontSize: 10,
                height: 20,
                bgcolor: sortBy === s.value ? `${COLORS.accentPrimary}30` : 'transparent',
                color: sortBy === s.value ? COLORS.accentPrimary : COLORS.textSecondary,
                borderColor: COLORS.borderColor,
              }}
            />
          ))}
        </Stack>
      </Box>

      {/* 因子列表 */}
      <Box sx={{ flex: 1, overflow: 'auto' }}>
        {errorMsg && (
          <Alert severity="error" sx={{ m: 1, fontSize: 11 }}>
            {errorMsg}
          </Alert>
        )}
        {CATEGORIES.map((cat) => {
          const rows = grouped[cat.id] || [];
          // 分钟线下不展示的分类折叠
          if (rows.length === 0) return null;
          return (
            <Box key={cat.id}>
              <Box
                onClick={() => setExpanded((s) => ({ ...s, [cat.id]: !s[cat.id] }))}
                sx={{
                  display: 'flex',
                  alignItems: 'center',
                  cursor: 'pointer',
                  px: 1.5,
                  py: 0.5,
                  bgcolor: COLORS.bgDefault,
                  borderBottom: `1px solid ${COLORS.borderColor}`,
                  '&:hover': { bgcolor: `${COLORS.bgHover}` },
                }}
              >
                {expanded[cat.id] ? (
                  <ExpandMoreIcon sx={{ fontSize: 14, color: COLORS.textSecondary }} />
                ) : (
                  <ChevronRightIcon sx={{ fontSize: 14, color: COLORS.textSecondary }} />
                )}
                <Typography sx={{ fontSize: 11, fontWeight: 600, color: COLORS.textSecondary, ml: 0.5, flex: 1 }}>
                  {cat.label} ({rows.length})
                </Typography>
              </Box>
              <Collapse in={expanded[cat.id]}>
                {rows.map((row) => (
                  <FactorRowItem
                    key={`${row.feature_id}_${row.sub_type}`}
                    row={row}
                    onWinRateClick={handleWinRateClick}
                    onToggleOverlay={() => toggleOverlay(row.feature_id)}
                  />
                ))}
              </Collapse>
            </Box>
          );
        })}
        {filteredRows.length === 0 && !isLoading && (
          <QuickStart
            currentCode={currentCode}
            currentKlineType={currentKlineType as KlineType}
            onApplied={() => {
              // 触发本面板的重新拉取
              setTimeout(() => handleRefresh(), 500);
            }}
          />
        )}
      </Box>
    </Box>
  );
}

/**
 * useFeatureEvaluations - 内部 hook 集合
 *
 * 行为对齐原 evaluationService.listEvaluations 并行调用：
 * 对每个 feature_id 触发一次 useGetEvaluationApiEventsEvaluationGet
 * 返回按 featureId 顺序的查询结果数组
 */
function useFeatureEvaluations(
  code: string,
  kline_type: KlineType,
  featureIds: EventFeatureId[],
) {
  // 拆分为独立 hook 调用以满足 React Rules of Hooks（featureIds 数量固定）
  const q1 = useGetEvaluationApiEventsEvaluationGet(
    { code, kline_type, feature_id: featureIds[0] },
    { query: { enabled: !!code && !!featureIds[0], select: selectListEvaluations } },
  );
  const q2 = useGetEvaluationApiEventsEvaluationGet(
    { code, kline_type, feature_id: featureIds[1] },
    { query: { enabled: !!code && !!featureIds[1], select: selectListEvaluations } },
  );
  const q3 = useGetEvaluationApiEventsEvaluationGet(
    { code, kline_type, feature_id: featureIds[2] },
    { query: { enabled: !!code && !!featureIds[2], select: selectListEvaluations } },
  );
  const q4 = useGetEvaluationApiEventsEvaluationGet(
    { code, kline_type, feature_id: featureIds[3] },
    { query: { enabled: !!code && !!featureIds[3], select: selectListEvaluations } },
  );
  const q5 = useGetEvaluationApiEventsEvaluationGet(
    { code, kline_type, feature_id: featureIds[4] },
    { query: { enabled: !!code && !!featureIds[4], select: selectListEvaluations } },
  );
  const q6 = useGetEvaluationApiEventsEvaluationGet(
    { code, kline_type, feature_id: featureIds[5] },
    { query: { enabled: !!code && !!featureIds[5], select: selectListEvaluations } },
  );
  const q7 = useGetEvaluationApiEventsEvaluationGet(
    { code, kline_type, feature_id: featureIds[6] },
    { query: { enabled: !!code && !!featureIds[6], select: selectListEvaluations } },
  );
  const q8 = useGetEvaluationApiEventsEvaluationGet(
    { code, kline_type, feature_id: featureIds[7] },
    { query: { enabled: !!code && !!featureIds[7], select: selectListEvaluations } },
  );
  const q9 = useGetEvaluationApiEventsEvaluationGet(
    { code, kline_type, feature_id: featureIds[8] },
    { query: { enabled: !!code && !!featureIds[8], select: selectListEvaluations } },
  );
  const q10 = useGetEvaluationApiEventsEvaluationGet(
    { code, kline_type, feature_id: featureIds[9] },
    { query: { enabled: !!code && !!featureIds[9], select: selectListEvaluations } },
  );

  return [q1, q2, q3, q4, q5, q6, q7, q8, q9, q10];
}

/** 统一的 select：解包 + 注入默认空 subtypes */
function selectListEvaluations(resp: unknown): ListEvaluationsResponse {
  const data = unwrap<ListEvaluationsResponse>(resp);
  if (!data) {
    return { code: '', feature_id: '', subtypes: [], count: 0 };
  }
  return {
    code: data.code ?? '',
    feature_id: data.feature_id ?? '',
    subtypes: data.subtypes ?? [],
    count: data.count ?? 0,
  };
}

/**
 * QuickStart - 因子面板空态"快速开始"引导（v1.1）
 * 一键应用 6 个 A 股经典预设组合，无需先做"信号订阅"的复杂配置。
 */
function QuickStart({
  currentCode,
  currentKlineType,
  onApplied,
}: {
  currentCode: string;
  currentKlineType: KlineType;
  onApplied: () => void;
}) {
  const [applying, setApplying] = useState<string | null>(null);
  const [msg, setMsg] = useState<string>('');

  // orval 拉预设列表
  const presetsQuery = useListPresetsApiEventsPresetsGet({
    query: {
      staleTime: 5 * 60_000,
      select: (resp) => unwrap<ListPresetsResponse>(resp)?.presets ?? [],
    },
  });

  const applyMutation = useApplyPresetApiEventsApplyPresetPost();

  const handleApply = async (presetId: string, name: string) => {
    setApplying(presetId);
    setMsg(`正在应用「${name}」...`);
    try {
      const resp = await applyMutation.mutateAsync({
        data: {
          code: currentCode,
          kline_type: currentKlineType as string,
          preset_id: presetId,
        },
      });
      const data = unwrap<ApplyPresetResponse>(resp);
      setMsg(`✓ ${data?.message ?? '应用成功'}`);
      onApplied();
      setTimeout(() => setMsg(''), 4000);
    } catch (e) {
      setMsg(`✗ 应用失败: ${(e as Error).message}`);
    } finally {
      setApplying(null);
    }
  };

  const presets = presetsQuery.data ?? [];

  if (presets.length === 0) {
    return (
      <Box sx={{ p: 2, textAlign: 'center' }}>
        <Typography sx={{ fontSize: 12, color: COLORS.textMuted, py: 3 }}>
          暂无因子数据，请先在「信号订阅」Tab 保存订阅
        </Typography>
      </Box>
    );
  }

  return (
    <Box sx={{ p: 1.5 }}>
      <Box
        sx={{
          p: 1.5,
          border: `1px dashed ${COLORS.accentPrimary}50`,
          borderRadius: 1,
          bgcolor: `${COLORS.accentPrimary}05`,
          textAlign: 'center',
        }}
      >
        <FlashOnIcon sx={{ fontSize: 22, color: COLORS.accentPrimary, mb: 0.5 }} />
        <Typography sx={{ fontSize: 12, fontWeight: 600, color: COLORS.textPrimary }}>
          因子展示为空
        </Typography>
        <Typography sx={{ fontSize: 10, color: COLORS.textMuted, mt: 0.5, lineHeight: 1.5 }}>
          选一个 A 股经典组合一键应用<br />系统将自动预计算 + 评测
        </Typography>
        {msg && (
          <Typography
            sx={{
              fontSize: 10,
              color: msg.startsWith('✓') ? COLORS.colorUp : msg.startsWith('✗') ? COLORS.colorDown : COLORS.textSecondary,
              mt: 0.5,
            }}
          >
            {msg}
          </Typography>
        )}
      </Box>
      <Box sx={{ mt: 1.5, display: 'flex', flexDirection: 'column', gap: 0.75 }}>
        {presets.map((p) => (
          <Button
            key={p.id}
            size="small"
            variant="outlined"
            disabled={applying !== null}
            onClick={() => handleApply(p.id, p.name)}
            sx={{
              fontSize: 10,
              textTransform: 'none',
              justifyContent: 'flex-start',
              borderColor: COLORS.borderColor,
              color: COLORS.textPrimary,
              py: 0.5,
            }}
          >
            {applying === p.id ? <CircularProgress size={10} sx={{ mr: 0.75 }} /> : null}
            <Box sx={{ textAlign: 'left', flex: 1 }}>
              <Box>
                <Chip
                  label={p.category}
                  size="small"
                  sx={{
                    height: 12,
                    fontSize: 8,
                    mr: 0.5,
                    bgcolor: `${COLORS.accentPrimary}20`,
                    color: COLORS.accentPrimary,
                  }}
                />
                <Box component="span" sx={{ fontWeight: 600, fontSize: 11 }}>
                  {p.name}
                </Box>
              </Box>
              <Typography
                sx={{
                  fontSize: 9,
                  color: COLORS.textMuted,
                  mt: 0.25,
                  lineHeight: 1.3,
                  textAlign: 'left',
                }}
              >
                {p.description}
              </Typography>
            </Box>
          </Button>
        ))}
      </Box>
    </Box>
  );
}

/** 因子行 */
function FactorRowItem({
  row,
  onWinRateClick,
  onToggleOverlay,
}: {
  row: FactorRow;
  onWinRateClick: (row: FactorRow) => void;
  onToggleOverlay: () => void;
}) {
  const cell = row.cell;
  const insufficient = !cell || cell.is_insufficient || (cell.sample_size < 5);
  const winRate = cell?.win_rate;
  const avgReturn = cell?.avg_return;
  const sample = cell?.sample_size || 0;

  // 胜率颜色
  let winColor: string = COLORS.textMuted;
  let WinIcon: typeof TrendingUpIcon = TrendingFlatIcon;
  if (!insufficient && typeof winRate === 'number') {
    if (winRate >= 55) {
      winColor = COLORS.colorUp;
      WinIcon = TrendingUpIcon;
    } else if (winRate < 45) {
      winColor = COLORS.colorDown;
      WinIcon = TrendingDownIcon;
    } else {
      winColor = COLORS.textSecondary;
      WinIcon = TrendingFlatIcon;
    }
  }

  // 实时情况
  const recent = row.recent_event;
  const recentLabel = recent
    ? `上次 ${recent.time_key.slice(5)}`
    : '未触发';

  return (
    <Box
      sx={{
        display: 'flex',
        alignItems: 'center',
        px: 1,
        py: 0.75,
        borderBottom: `1px solid ${COLORS.borderColor}`,
        opacity: row.enabled ? 1 : 0.5,
        transition: 'opacity 0.15s',
        '&:hover': { bgcolor: `${COLORS.bgHover}` },
      }}
    >
      <Checkbox
        size="small"
        checked={row.enabled}
        onChange={onToggleOverlay}
        sx={{ p: 0.25, mr: 0.5, color: COLORS.textSecondary, '&.Mui-checked': { color: COLORS.accentPrimary } }}
      />
      <Box sx={{ flex: 1, minWidth: 0 }}>
        <Typography
          sx={{
            fontSize: 11,
            fontWeight: 500,
            color: COLORS.textPrimary,
            overflow: 'hidden',
            textOverflow: 'ellipsis',
            whiteSpace: 'nowrap',
          }}
        >
          {row.display_name}
        </Typography>
        <Stack direction="row" alignItems="center" spacing={0.75} sx={{ mt: 0.25 }}>
          <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
            {insufficient ? '—' : `n=${sample}`}
          </Typography>
          <Stack
            direction="row"
            alignItems="center"
            spacing={0.25}
            onClick={() => !insufficient && onWinRateClick(row)}
            sx={{
              cursor: insufficient ? 'default' : 'pointer',
              '&:hover': !insufficient ? { textDecoration: 'underline' } : undefined,
            }}
          >
            <WinIcon sx={{ fontSize: 11, color: winColor }} />
            <Typography sx={{ fontSize: 11, color: winColor, fontWeight: 600 }}>
              {insufficient
                ? '—'
                : typeof winRate === 'number'
                ? `${winRate.toFixed(0)}%`
                : '—'}
            </Typography>
          </Stack>
          <Typography sx={{ fontSize: 10, color: COLORS.textMuted, ml: 'auto' }}>
            {recentLabel}
          </Typography>
        </Stack>
      </Box>
    </Box>
  );
}
