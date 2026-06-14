/**
 * FactorStatsPanel - 基于因子系统的统计面板（消费端 UI 模块 ④-补充）
 *
 * 数据源（对齐 因子系统-项目落地实操指南 §6.6.1）：
 * - factor_value 表 → 因子当前值 / 均值 / 标准差
 * - event_evaluation 表 → 事件胜率 / 均收益
 * - event_log 表 → 最近一次触发
 *
 * 与 FactorSummaryPanel 的关系：
 * - FactorSummaryPanel（K线图左侧，280px）：轻量摘要，按类别折叠
 * - FactorStatsPanel（本组件，Tab）：详细数据，可按列排序，可按 K线类型切换
 *
 * 位置：中栏下方 Tab 区的 `stats` 路由
 */

import { useMemo, useState } from 'react';
import {
  Box,
  Typography,
  CircularProgress,
  Alert,
  IconButton,
  Tooltip,
  Chip,
  Stack,
  ToggleButton,
  ToggleButtonGroup,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Paper,
  Divider,
} from '@mui/material';
import RefreshIcon from '@mui/icons-material/Refresh';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import TrendingFlatIcon from '@mui/icons-material/TrendingFlat';
import TrendingDownIcon from '@mui/icons-material/TrendingDown';
import { COLORS, STALE_TIMES } from '@/config/constants';
import { useStockStore } from '@/stores/useStockStore';
import { useEventStore } from '@/stores/useEventStore';
import { eventService } from '@/services/eventService';
import {
  useFactorStats,
  FACTOR_NAME_ZH,
  type FactorStatSummary,
  type EventStatSummary,
} from '../hooks/useFactorStats';
import EventTraceDialog from '@/components/common/EventTraceDialog';
import type { KlineType, FactorEvent } from '@/types/event';
import type { FactorId } from '@/types/factorValue';

// ============================================================
// 工具函数
// ============================================================

/** 数值格式化：保留 N 位小数 */
function fmt(v: number | null | undefined, digits = 2, suffix = ''): string {
  if (v == null || !Number.isFinite(v)) return '—';
  return `${v.toFixed(digits)}${suffix}`;
}

/** 百分比颜色（A股红涨绿跌） */
function pctColor(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return COLORS.textMuted;
  if (v > 0) return COLORS.colorUp;
  if (v < 0) return COLORS.colorDown;
  return COLORS.textSecondary;
}

/** 胜率颜色：>55% 优，<45% 差，中间持平 */
function winRateColor(rate: number | null | undefined): string {
  if (rate == null || !Number.isFinite(rate)) return COLORS.textMuted;
  if (rate >= 55) return COLORS.colorUp;
  if (rate < 45) return COLORS.colorDown;
  return COLORS.textSecondary;
}

// ============================================================
// 子组件
// ============================================================

/** 因子行 */
function FactorRow({ f }: { f: FactorStatSummary }) {
  const { factor_id, latest, mean, std, change_pct, count, has_data } = f;
  const name = FACTOR_NAME_ZH[factor_id] || factor_id;
  return (
    <TableRow hover>
      <TableCell sx={{ py: 0.75 }}>
        <Typography sx={{ fontSize: 12, color: COLORS.textPrimary, fontWeight: 500 }}>
          {name}
        </Typography>
        <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
          {factor_id}
        </Typography>
      </TableCell>
      <TableCell align="right" sx={{ fontFamily: 'monospace', py: 0.75 }}>
        {has_data ? (
          <Typography
            sx={{
              fontSize: 12,
              fontWeight: 600,
              color: latest != null ? COLORS.textPrimary : COLORS.textMuted,
            }}
          >
            {fmt(latest, 2)}
          </Typography>
        ) : (
          <Typography sx={{ fontSize: 12, color: COLORS.textMuted }}>—</Typography>
        )}
      </TableCell>
      <TableCell align="right" sx={{ fontFamily: 'monospace', py: 0.75, color: COLORS.textSecondary }}>
        {has_data ? fmt(mean, 2) : '—'}
      </TableCell>
      <TableCell align="right" sx={{ fontFamily: 'monospace', py: 0.75, color: COLORS.textSecondary }}>
        {has_data ? fmt(std, 2) : '—'}
      </TableCell>
      <TableCell align="right" sx={{ fontFamily: 'monospace', py: 0.75 }}>
        {has_data && change_pct != null ? (
          <Typography sx={{ fontSize: 12, color: pctColor(change_pct) }}>
            {change_pct >= 0 ? '+' : ''}
            {change_pct.toFixed(2)}%
          </Typography>
        ) : (
          <Typography sx={{ fontSize: 12, color: COLORS.textMuted }}>—</Typography>
        )}
      </TableCell>
      <TableCell align="right" sx={{ py: 0.75 }}>
        <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>n={count}</Typography>
      </TableCell>
    </TableRow>
  );
}

/** 事件行 */
function EventRow({
  e,
  onClick,
}: {
  e: EventStatSummary;
  onClick: (e: EventStatSummary) => void;
}) {
  const { name_zh, win_rate_5d, win_rate_20d, avg_return_5d, avg_return_20d, sample_size, recent, has_data } = e;
  const WinIcon =
    !has_data || win_rate_5d == null
      ? TrendingFlatIcon
      : win_rate_5d >= 55
      ? TrendingUpIcon
      : win_rate_5d < 45
      ? TrendingDownIcon
      : TrendingFlatIcon;
  return (
    <TableRow hover sx={{ cursor: has_data ? 'pointer' : 'default' }} onClick={() => has_data && onClick(e)}>
      <TableCell sx={{ py: 0.75 }}>
        <Typography sx={{ fontSize: 12, color: COLORS.textPrimary, fontWeight: 500 }}>
          {name_zh}
        </Typography>
        <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
          {e.feature_id} / {e.sub_type}
        </Typography>
      </TableCell>
      <TableCell align="center" sx={{ py: 0.75 }}>
        {has_data ? (
          <Stack direction="row" alignItems="center" justifyContent="center" spacing={0.5}>
            <WinIcon sx={{ fontSize: 12, color: winRateColor(win_rate_5d) }} />
            <Typography
              sx={{
                fontSize: 12,
                fontWeight: 600,
                fontFamily: 'monospace',
                color: winRateColor(win_rate_5d),
              }}
            >
              {fmt(win_rate_5d, 0)}%
            </Typography>
          </Stack>
        ) : (
          <Typography sx={{ fontSize: 12, color: COLORS.textMuted }}>—</Typography>
        )}
      </TableCell>
      <TableCell align="center" sx={{ py: 0.75 }}>
        {has_data ? (
          <Typography
            sx={{
              fontSize: 12,
              fontFamily: 'monospace',
              color: pctColor(avg_return_5d),
            }}
          >
            {avg_return_5d != null
              ? `${avg_return_5d >= 0 ? '+' : ''}${avg_return_5d.toFixed(2)}%`
              : '—'}
          </Typography>
        ) : (
          <Typography sx={{ fontSize: 12, color: COLORS.textMuted }}>—</Typography>
        )}
      </TableCell>
      <TableCell align="center" sx={{ py: 0.75 }}>
        {has_data ? (
          <Typography
            sx={{
              fontSize: 12,
              fontFamily: 'monospace',
              color: winRateColor(win_rate_20d),
            }}
          >
            {fmt(win_rate_20d, 0)}%
          </Typography>
        ) : (
          <Typography sx={{ fontSize: 12, color: COLORS.textMuted }}>—</Typography>
        )}
      </TableCell>
      <TableCell align="center" sx={{ py: 0.75 }}>
        {has_data ? (
          <Typography
            sx={{
              fontSize: 12,
              fontFamily: 'monospace',
              color: pctColor(avg_return_20d),
            }}
          >
            {avg_return_20d != null
              ? `${avg_return_20d >= 0 ? '+' : ''}${avg_return_20d.toFixed(2)}%`
              : '—'}
          </Typography>
        ) : (
          <Typography sx={{ fontSize: 12, color: COLORS.textMuted }}>—</Typography>
        )}
      </TableCell>
      <TableCell align="right" sx={{ py: 0.75 }}>
        <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>n={sample_size}</Typography>
      </TableCell>
      <TableCell sx={{ py: 0.75 }}>
        <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
          {recent ? `上次 ${recent.time_key.slice(5)}` : '未触发'}
        </Typography>
      </TableCell>
    </TableRow>
  );
}

// ============================================================
// 主组件
// ============================================================

export default function FactorStatsPanel() {
  const currentStock = useStockStore((s) => s.currentStock);
  const currentStockInfo = useStockStore((s) => s.currentStockInfo);
  const currentKlineType = useStockStore((s) => s.currentKlineType);
  const code = currentStockInfo?.code || currentStock || '';

  // K线类型选择
  const klineTypes: KlineType[] = ['K_DAY', 'K_60M', 'K_WEEK', 'K_MON'];
  const [kline, setKline] = useState<KlineType>((currentKlineType as KlineType) || 'K_DAY');

  // 排序方式
  const [eventSortBy, setEventSortBy] = useState<'win_rate' | 'sample_size' | 'avg_return'>('win_rate');

  // 弹窗
  const focusEvent = useEventStore((s) => s.focusEvent);
  const [traceEvent, setTraceEvent] = useState<FactorEvent | null>(null);

  // 拉数据
  const { data, isLoading, error, refetch, isFetching } = useFactorStats({
    code,
    kline_type: kline,
    enabled: !!code,
  });

  // 排序事件
  const sortedEvents = useMemo(() => {
    if (!data?.events) return [];
    const arr = [...data.events];
    arr.sort((a, b) => {
      if (eventSortBy === 'win_rate') {
        return (b.win_rate_5d ?? -1) - (a.win_rate_5d ?? -1);
      }
      if (eventSortBy === 'sample_size') {
        return b.sample_size - a.sample_size;
      }
      return (b.avg_return_5d ?? -1) - (a.avg_return_5d ?? -1);
    });
    return arr;
  }, [data?.events, eventSortBy]);

  // 点击事件行 → 打开追溯弹窗
  const handleEventRowClick = (e: EventStatSummary) => {
    if (e.recent) {
      setTraceEvent(e.recent);
      focusEvent(e.recent);
    } else {
      // 没有最近事件时拉一条
      eventService
        .listEvents({
          code,
          kline_type: kline,
          feature_id: e.feature_id,
          sub_type: e.sub_type,
          limit: 1,
        })
        .then((resp) => {
          if (resp.events.length > 0) {
            setTraceEvent(resp.events[0]);
            focusEvent(resp.events[0]);
          }
        })
        .catch(() => {});
    }
  };

  if (!code) {
    return (
      <Box sx={{ p: 3, textAlign: 'center' }}>
        <Typography sx={{ fontSize: 12, color: COLORS.textMuted }}>
          请先在左侧选择股票
        </Typography>
      </Box>
    );
  }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      {/* 工具栏 */}
      <Box
        sx={{
          display: 'flex',
          alignItems: 'center',
          gap: 1,
          p: 1.5,
          borderBottom: `1px solid ${COLORS.borderColor}`,
          flexWrap: 'wrap',
        }}
      >
        <Box sx={{ flex: 1, minWidth: 140 }}>
          <Typography sx={{ fontSize: 13, fontWeight: 600, color: COLORS.textPrimary }}>
            因子统计概览
          </Typography>
          <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
            {currentStockInfo?.name || code} · {kline} · 数据来源 factor_value + event_evaluation
          </Typography>
        </Box>

        {/* K线类型切换 */}
        <ToggleButtonGroup
          size="small"
          value={kline}
          exclusive
          onChange={(_, v) => v && setKline(v)}
          sx={{
            '& .MuiToggleButton-root': {
              fontSize: 10,
              px: 1,
              py: 0.25,
              color: COLORS.textSecondary,
              borderColor: COLORS.borderColor,
              '&.Mui-selected': {
                color: COLORS.accentPrimary,
                bgcolor: `${COLORS.accentPrimary}20`,
              },
            },
          }}
        >
          {klineTypes.map((kt) => (
            <ToggleButton key={kt} value={kt}>
              {kt.replace('K_', '')}
            </ToggleButton>
          ))}
        </ToggleButtonGroup>

        <Tooltip title="刷新">
          <IconButton size="small" onClick={() => refetch()} disabled={isFetching}>
            {isFetching ? <CircularProgress size={14} /> : <RefreshIcon sx={{ fontSize: 16 }} />}
          </IconButton>
        </Tooltip>
      </Box>

      {error && (
        <Alert severity="error" sx={{ m: 1, fontSize: 11 }}>
          {(error as Error).message}
        </Alert>
      )}

      {/* 主体：两张表 */}
      <Box sx={{ flex: 1, overflow: 'auto', p: 1.5 }}>
        {isLoading && !data ? (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 6 }}>
            <CircularProgress size={24} />
          </Box>
        ) : !data ? null : (
          <Stack spacing={2}>
            {/* ── 因子值摘要表 ── */}
            <Box>
              <Stack direction="row" alignItems="center" spacing={1} sx={{ mb: 1 }}>
                <Typography sx={{ fontSize: 13, fontWeight: 600, color: COLORS.textPrimary }}>
                  因子值摘要
                </Typography>
                <Chip
                  label={`${data.factors.length} 个核心因子`}
                  size="small"
                  sx={{ fontSize: 10, height: 18, bgcolor: COLORS.bgHover, color: COLORS.textMuted }}
                />
                <Typography sx={{ fontSize: 10, color: COLORS.textMuted, ml: 'auto' }}>
                  数据源: factor_value 表
                </Typography>
              </Stack>
              <TableContainer component={Paper} sx={{ bgcolor: COLORS.bgPaper }}>
                <Table size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell sx={{ bgcolor: COLORS.bgDefault, fontSize: 11, fontWeight: 600, color: COLORS.textSecondary }}>
                        因子
                      </TableCell>
                      <TableCell align="right" sx={{ bgcolor: COLORS.bgDefault, fontSize: 11, fontWeight: 600, color: COLORS.textSecondary }}>
                        最新值
                      </TableCell>
                      <TableCell align="right" sx={{ bgcolor: COLORS.bgDefault, fontSize: 11, fontWeight: 600, color: COLORS.textSecondary }}>
                        均值
                      </TableCell>
                      <TableCell align="right" sx={{ bgcolor: COLORS.bgDefault, fontSize: 11, fontWeight: 600, color: COLORS.textSecondary }}>
                        标准差
                      </TableCell>
                      <TableCell align="right" sx={{ bgcolor: COLORS.bgDefault, fontSize: 11, fontWeight: 600, color: COLORS.textSecondary }}>
                        变化
                      </TableCell>
                      <TableCell align="right" sx={{ bgcolor: COLORS.bgDefault, fontSize: 11, fontWeight: 600, color: COLORS.textSecondary }}>
                        样本
                      </TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {data.factors.map((f) => (
                      <FactorRow key={f.factor_id} f={f} />
                    ))}
                    {data.factors.length === 0 && (
                      <TableRow>
                        <TableCell colSpan={6} sx={{ textAlign: 'center', py: 3, color: COLORS.textMuted, fontSize: 12 }}>
                          暂无因子值数据。请先在"信号订阅"面板保存订阅，触发预计算。
                        </TableCell>
                      </TableRow>
                    )}
                  </TableBody>
                </Table>
              </TableContainer>
            </Box>

            <Divider />

            {/* ── 事件评测表 ── */}
            <Box>
              <Stack direction="row" alignItems="center" spacing={1} sx={{ mb: 1 }}>
                <Typography sx={{ fontSize: 13, fontWeight: 600, color: COLORS.textPrimary }}>
                  事件胜率评测
                </Typography>
                <Chip
                  label={`${data.events.length} 个信号实例`}
                  size="small"
                  sx={{ fontSize: 10, height: 18, bgcolor: COLORS.bgHover, color: COLORS.textMuted }}
                />
                <Typography sx={{ fontSize: 10, color: COLORS.textMuted, ml: 'auto' }}>
                  数据源: event_evaluation + event_log 表
                </Typography>
              </Stack>

              <Stack direction="row" spacing={0.5} sx={{ mb: 1 }}>
                {[
                  { value: 'win_rate' as const, label: '按胜率' },
                  { value: 'sample_size' as const, label: '按样本' },
                  { value: 'avg_return' as const, label: '按均收益' },
                ].map((s) => (
                  <Chip
                    key={s.value}
                    label={s.label}
                    size="small"
                    variant={eventSortBy === s.value ? 'filled' : 'outlined'}
                    onClick={() => setEventSortBy(s.value)}
                    sx={{
                      fontSize: 10,
                      height: 22,
                      bgcolor: eventSortBy === s.value ? `${COLORS.accentPrimary}30` : 'transparent',
                      color: eventSortBy === s.value ? COLORS.accentPrimary : COLORS.textSecondary,
                      borderColor: COLORS.borderColor,
                    }}
                  />
                ))}
              </Stack>

              <TableContainer component={Paper} sx={{ bgcolor: COLORS.bgPaper, maxHeight: 480 }}>
                <Table size="small" stickyHeader>
                  <TableHead>
                    <TableRow>
                      <TableCell sx={{ bgcolor: COLORS.bgDefault, fontSize: 11, fontWeight: 600, color: COLORS.textSecondary, minWidth: 130 }}>
                        信号
                      </TableCell>
                      <TableCell align="center" sx={{ bgcolor: COLORS.bgDefault, fontSize: 11, fontWeight: 600, color: COLORS.textSecondary }}>
                        5日胜率
                      </TableCell>
                      <TableCell align="center" sx={{ bgcolor: COLORS.bgDefault, fontSize: 11, fontWeight: 600, color: COLORS.textSecondary }}>
                        5日均收益
                      </TableCell>
                      <TableCell align="center" sx={{ bgcolor: COLORS.bgDefault, fontSize: 11, fontWeight: 600, color: COLORS.textSecondary }}>
                        20日胜率
                      </TableCell>
                      <TableCell align="center" sx={{ bgcolor: COLORS.bgDefault, fontSize: 11, fontWeight: 600, color: COLORS.textSecondary }}>
                        20日均收益
                      </TableCell>
                      <TableCell align="right" sx={{ bgcolor: COLORS.bgDefault, fontSize: 11, fontWeight: 600, color: COLORS.textSecondary }}>
                        样本
                      </TableCell>
                      <TableCell sx={{ bgcolor: COLORS.bgDefault, fontSize: 11, fontWeight: 600, color: COLORS.textSecondary }}>
                        最近触发
                      </TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {sortedEvents.map((e) => (
                      <EventRow
                        key={`${e.feature_id}_${e.sub_type}`}
                        e={e}
                        onClick={handleEventRowClick}
                      />
                    ))}
                    {sortedEvents.length === 0 && (
                      <TableRow>
                        <TableCell colSpan={7} sx={{ textAlign: 'center', py: 3, color: COLORS.textMuted, fontSize: 12 }}>
                          暂无事件评测数据。请先在"信号订阅"面板保存订阅，触发预计算。
                        </TableCell>
                      </TableRow>
                    )}
                  </TableBody>
                </Table>
              </TableContainer>
            </Box>
          </Stack>
        )}
      </Box>

      {/* 事件追溯弹窗 */}
      <EventTraceDialog
        event={traceEvent}
        onClose={() => setTraceEvent(null)}
      />
    </Box>
  );
}

// ============================================================
// 工具函数导出
// ============================================================

/** 对外暴露 STALE_TIMES 引用，避免循环依赖时引用不存在的常量 */
export { STALE_TIMES };

// 类型导出
export type { FactorId, FactorStatSummary, EventStatSummary };
