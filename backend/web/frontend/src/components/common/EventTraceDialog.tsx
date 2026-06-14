/**
 * EventTraceDialog - 事件追溯弹窗（消费端 UI 模块 ⑧）
 *
 * 设计目标（对齐 消费端UI设计规范.md §9）：
 * - 一个弹窗，N 种入口，统一体验
 * - 所有可点击的数字（统计面板的数值、信号预警的胜率格、K线标记、评测面板的格）都导向此弹窗
 * - 显示"数字 → 来源表 → 原始K线"的完整追溯链
 * - 支持"定位到K线"
 *
 * 追溯链结构：
 * ① 事件: feature_id / sub_type / direction / time_key / trigger_price
 * ② 因子值: factor_values 字典 + 来源 factor_value 表
 * ③ 原始K线: time_key 对应 kline_cache 中的 open/high/low/close/volume
 * ④ 历史同类事件: 同 feature_id+sub_type 的所有触发记录
 */

import { useEffect, useState, useMemo } from 'react';
import {
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Button,
  Box,
  Typography,
  IconButton,
  Stack,
  Chip,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Paper,
  Divider,
  CircularProgress,
  Tooltip,
  Collapse,
} from '@mui/material';
import CloseIcon from '@mui/icons-material/Close';
import GpsFixedIcon from '@mui/icons-material/GpsFixed';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import ContentCopyIcon from '@mui/icons-material/ContentCopy';
import { COLORS } from '@/config/constants';
import { useEventStore } from '@/stores/useEventStore';
import { eventService } from '@/services/eventService';
import { evaluationService } from '@/services/evaluationService';
import { useStockStore } from '@/stores/useStockStore';
import type {
  FactorEvent,
  EventFeatureId,
} from '@/types/event';
import type { EventEvaluationRow } from '@/types/evaluation';

interface EventTraceDialogProps {
  /** 事件对象（可来自 eventStore.focusedEvent 或外部传入） */
  event: FactorEvent | null;
  /** 自定义标题（用于统计面板"高换手日"等场景） */
  title?: string;
  /** 自定义追溯链起点描述 */
  traceOrigin?: string;
  /** 关闭 */
  onClose: () => void;
  /** 定位到K线（让父组件跳转） */
  onLocateKLine?: (time_key: string) => void;
  /** 叠加到K线 */
  onOverlayToChart?: (feature_id: EventFeatureId) => void;
}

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

const DIRECTION_LABEL: Record<-1 | 0 | 1, { text: string; color: string }> = {
  1: { text: '看多', color: COLORS.colorUp },
  '-1': { text: '看空', color: COLORS.colorDown },
  0: { text: '中性', color: COLORS.textSecondary },
} as Record<-1 | 0 | 1, { text: string; color: string }>;

function formatTimeKey(t: string): string {
  if (!t) return '';
  return t.replace('T', ' ').replace('.000', '').slice(0, 16);
}

function copyText(text: string) {
  try {
    navigator.clipboard?.writeText(text);
  } catch (e) {
    // ignore
  }
}

export default function EventTraceDialog({
  event,
  title,
  traceOrigin,
  onClose,
  onLocateKLine,
  onOverlayToChart,
}: EventTraceDialogProps) {
  const [historyEvents, setHistoryEvents] = useState<FactorEvent[]>([]);
  const [evaluation, setEvaluation] = useState<EventEvaluationRow[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [loadingEvaluation, setLoadingEvaluation] = useState(false);
  const [historyExpanded, setHistoryExpanded] = useState(true);

  const currentStockInfo = useStockStore((s) => s.currentStockInfo);
  const currentStock = useStockStore((s) => s.currentStock);
  const currentCode = currentStockInfo?.code || currentStock || '';
  const currentKlineType = useStockStore((s) => s.currentKlineType);

  // 拉历史同类事件
  useEffect(() => {
    if (!event) {
      setHistoryEvents([]);
      setEvaluation([]);
      return;
    }
    let cancelled = false;
    setLoadingHistory(true);
    setLoadingEvaluation(true);

    eventService
      .listEvents({
        code: currentCode,
        kline_type: currentKlineType as never,
        feature_id: event.feature_id,
        sub_type: event.sub_type,
        limit: 100,
      })
      .then((resp) => {
        if (!cancelled) setHistoryEvents(resp.events);
      })
      .catch((e) => {
        console.error('load history events error', e);
      })
      .finally(() => {
        if (!cancelled) setLoadingHistory(false);
      });

    evaluationService
      .listEvaluations({
        code: currentCode,
        kline_type: currentKlineType as never,
        feature_id: event.feature_id,
      })
      .then((resp) => {
        if (cancelled) return;
        const filtered = resp.subtypes.filter((s) => s.sub_type === event.sub_type);
        setEvaluation(filtered);
      })
      .catch((e) => {
        console.error('load evaluation error', e);
      })
      .finally(() => {
        if (!cancelled) setLoadingEvaluation(false);
      });

    return () => {
      cancelled = true;
    };
  }, [event, currentCode, currentKlineType]);

  const directionInfo = useMemo(() => {
    if (!event) return null;
    return DIRECTION_LABEL[event.direction as -1 | 0 | 1] || DIRECTION_LABEL[0];
  }, [event]);

  if (!event) return null;

  const featureName = FEATURE_NAME_ZH[event.feature_id] || event.feature_id;
  const factorValues = event.factor_values || {};
  const historyCount = historyEvents.length;
  const idx = historyEvents.findIndex((e) => e.id === event.id || e.time_key === event.time_key);
  const currentIndex = idx >= 0 ? idx + 1 : 1;

  return (
    <Dialog
      open={!!event}
      onClose={onClose}
      maxWidth="md"
      fullWidth
      PaperProps={{
        sx: {
          bgcolor: COLORS.bgPaper,
          border: `1px solid ${COLORS.borderColor}`,
        },
      }}
    >
      <DialogTitle
        sx={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          borderBottom: `1px solid ${COLORS.borderColor}`,
          py: 1.25,
        }}
      >
        <Stack direction="row" alignItems="center" spacing={1.5}>
          <Typography sx={{ fontSize: 14, fontWeight: 600, color: COLORS.textPrimary }}>
            {title || `${featureName} ${event.sub_type}`}
          </Typography>
          {directionInfo && (
            <Chip
              label={directionInfo.text}
              size="small"
              sx={{
                bgcolor: `${directionInfo.color}20`,
                color: directionInfo.color,
                fontSize: 11,
                height: 20,
              }}
            />
          )}
          <Chip
            label={`${event.time_key}`}
            size="small"
            variant="outlined"
            sx={{
              fontSize: 11,
              height: 20,
              borderColor: COLORS.borderColor,
              color: COLORS.textSecondary,
            }}
          />
        </Stack>
        <IconButton size="small" onClick={onClose} sx={{ color: COLORS.textSecondary }}>
          <CloseIcon fontSize="small" />
        </IconButton>
      </DialogTitle>

      <DialogContent dividers sx={{ p: 2 }}>
        {/* ① 事件 */}
        <SectionTitle>① 事件</SectionTitle>
        <Box
          sx={{
            p: 1.5,
            bgcolor: COLORS.bgDefault,
            border: `1px solid ${COLORS.borderColor}`,
            borderRadius: 1,
            mb: 2,
          }}
        >
          <DataRow
            label="事件ID"
            value={event.feature_id}
            copyable
          />
          <DataRow
            label="子类型"
            value={event.sub_type}
            copyable
          />
          <DataRow
            label="方向"
            value={directionInfo ? directionInfo.text : '-'}
            valueColor={directionInfo?.color}
          />
          <DataRow label="触发时间" value={formatTimeKey(event.time_key)} />
          <DataRow
            label="触发价"
            value={event.trigger_price != null ? event.trigger_price.toFixed(2) : '-'}
            valueColor={COLORS.accentPrimary}
          />
        </Box>

        {/* ② 因子值 */}
        <SectionTitle>② 触发时因子值</SectionTitle>
        <Box
          sx={{
            p: 1.5,
            bgcolor: COLORS.bgDefault,
            border: `1px solid ${COLORS.borderColor}`,
            borderRadius: 1,
            mb: 2,
          }}
        >
          {Object.keys(factorValues).length === 0 ? (
            <Typography sx={{ fontSize: 12, color: COLORS.textMuted }}>
              暂无因子值快照
            </Typography>
          ) : (
            <Box
              sx={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))',
                gap: 1,
              }}
            >
              {Object.entries(factorValues).map(([k, v]) => (
                <Box
                  key={k}
                  sx={{
                    p: 0.75,
                    bgcolor: COLORS.bgPaper,
                    border: `1px solid ${COLORS.borderColor}`,
                    borderRadius: 0.5,
                  }}
                >
                  <Typography sx={{ fontSize: 10, color: COLORS.textMuted, mb: 0.25 }}>
                    {k}
                  </Typography>
                  <Typography
                    sx={{
                      fontSize: 13,
                      fontFamily: 'monospace',
                      color: COLORS.textPrimary,
                    }}
                  >
                    {typeof v === 'number' ? v.toFixed(2) : String(v)}
                  </Typography>
                </Box>
              ))}
            </Box>
          )}
          <Typography sx={{ fontSize: 10, color: COLORS.textMuted, mt: 1 }}>
            来源: <code>factor_value</code> 表 (code, kline_type, factor_id, time_key={event.time_key})
          </Typography>
        </Box>

        {/* ③ 原始K线 */}
        <SectionTitle>③ 原始K线</SectionTitle>
        <Box
          sx={{
            p: 1.5,
            bgcolor: COLORS.bgDefault,
            border: `1px solid ${COLORS.borderColor}`,
            borderRadius: 1,
            mb: 2,
          }}
        >
          <DataRow label="time_key" value={event.time_key} copyable />
          <DataRow
            label="触发价（close）"
            value={event.trigger_price != null ? event.trigger_price.toFixed(2) : '-'}
            valueColor={COLORS.accentPrimary}
          />
          <Typography sx={{ fontSize: 10, color: COLORS.textMuted, mt: 1 }}>
            来源: <code>kline_cache</code> 表 (code={currentCode}, kline_type={currentKlineType})
          </Typography>
        </Box>

        {traceOrigin && (
          <Box sx={{ mb: 2 }}>
            <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
              追溯起点: {traceOrigin}
            </Typography>
          </Box>
        )}

        {/* ④ 评测摘要（固定显示） */}
        <SectionTitle>④ 评测摘要</SectionTitle>
        <Box sx={{ mb: 2 }}>
          {loadingEvaluation ? (
            <CircularProgress size={16} />
          ) : evaluation.length === 0 ? (
            <Typography sx={{ fontSize: 12, color: COLORS.textMuted }}>
              暂无评测数据（样本可能不足）
            </Typography>
          ) : (
            <TableContainer component={Paper} sx={{ bgcolor: COLORS.bgPaper }}>
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell sx={{ fontSize: 11, color: COLORS.textSecondary }}>
                      持有期
                    </TableCell>
                    <TableCell align="right" sx={{ fontSize: 11, color: COLORS.textSecondary }}>
                      样本数
                    </TableCell>
                    <TableCell align="right" sx={{ fontSize: 11, color: COLORS.textSecondary }}>
                      胜率
                    </TableCell>
                    <TableCell align="right" sx={{ fontSize: 11, color: COLORS.textSecondary }}>
                      均收益
                    </TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {evaluation[0]?.evaluations &&
                    Object.entries(evaluation[0].evaluations)
                      .sort((a, b) => Number(a[0]) - Number(b[0]))
                      .map(([hp, ev]) => (
                        <TableRow key={hp}>
                          <TableCell sx={{ fontSize: 12 }}>{hp}期</TableCell>
                          <TableCell
                            align="right"
                            sx={{ fontSize: 12, color: ev.sample_insufficient ? COLORS.textMuted : COLORS.textPrimary }}
                          >
                            {ev.sample_size}
                            {ev.sample_insufficient && ' (样本不足)'}
                          </TableCell>
                          <TableCell
                            align="right"
                            sx={{
                              fontSize: 12,
                              color: ev.sample_insufficient
                                ? COLORS.textMuted
                                : ev.win_rate >= 50
                                ? COLORS.colorUp
                                : COLORS.colorDown,
                            }}
                          >
                            {ev.sample_insufficient ? '—' : `${ev.win_rate.toFixed(1)}%`}
                          </TableCell>
                          <TableCell
                            align="right"
                            sx={{
                              fontSize: 12,
                              color: ev.avg_return > 0 ? COLORS.colorUp : COLORS.colorDown,
                            }}
                          >
                            {ev.avg_return > 0 ? '+' : ''}
                            {ev.avg_return.toFixed(2)}%
                          </TableCell>
                        </TableRow>
                      ))}
                </TableBody>
              </Table>
            </TableContainer>
          )}
        </Box>

        {/* ⑤ 历史同类事件 */}
        <Box
          sx={{
            display: 'flex',
            alignItems: 'center',
            cursor: 'pointer',
            mb: 1,
          }}
          onClick={() => setHistoryExpanded((v) => !v)}
        >
          {historyExpanded ? (
            <ExpandMoreIcon sx={{ fontSize: 16, color: COLORS.textSecondary }} />
          ) : (
            <ChevronRightIcon sx={{ fontSize: 16, color: COLORS.textSecondary }} />
          )}
          <Typography
            sx={{ fontSize: 12, fontWeight: 600, color: COLORS.textSecondary, ml: 0.5 }}
          >
            ⑤ 历史同类事件 ({historyCount} 次{idx >= 0 ? `, 当前第 ${currentIndex} 次` : ''})
          </Typography>
        </Box>
        <Collapse in={historyExpanded}>
          {loadingHistory ? (
            <CircularProgress size={16} />
          ) : historyEvents.length === 0 ? (
            <Typography sx={{ fontSize: 12, color: COLORS.textMuted, p: 1 }}>
              暂无历史同类事件
            </Typography>
          ) : (
            <TableContainer
              component={Paper}
              sx={{ bgcolor: COLORS.bgPaper, maxHeight: 280 }}
            >
              <Table size="small" stickyHeader>
                <TableHead>
                  <TableRow>
                    <TableCell sx={{ fontSize: 11, color: COLORS.textSecondary }}>
                      日期
                    </TableCell>
                    <TableCell align="right" sx={{ fontSize: 11, color: COLORS.textSecondary }}>
                      触发价
                    </TableCell>
                    <TableCell align="center" sx={{ fontSize: 11, color: COLORS.textSecondary }}>
                      方向
                    </TableCell>
                    <TableCell align="center" sx={{ fontSize: 11, color: COLORS.textSecondary }}>
                      操作
                    </TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {historyEvents.map((h) => {
                    const isCurrent = h.id === event.id || h.time_key === event.time_key;
                    return (
                      <TableRow
                        key={`${h.id}_${h.time_key}`}
                        sx={{
                          bgcolor: isCurrent ? `${COLORS.accentPrimary}20` : 'inherit',
                        }}
                      >
                        <TableCell sx={{ fontSize: 12 }}>{h.time_key}</TableCell>
                        <TableCell align="right" sx={{ fontSize: 12 }}>
                          {h.trigger_price != null ? h.trigger_price.toFixed(2) : '-'}
                        </TableCell>
                        <TableCell align="center" sx={{ fontSize: 12 }}>
                          {h.direction > 0 ? '↑' : h.direction < 0 ? '↓' : '·'}
                        </TableCell>
                        <TableCell align="center">
                          {onLocateKLine && (
                            <Tooltip title="定位到K线">
                              <IconButton
                                size="small"
                                onClick={() => onLocateKLine(h.time_key)}
                                sx={{ color: COLORS.accentPrimary }}
                              >
                                <GpsFixedIcon sx={{ fontSize: 14 }} />
                              </IconButton>
                            </Tooltip>
                          )}
                        </TableCell>
                      </TableRow>
                    );
                  })}
                </TableBody>
              </Table>
            </TableContainer>
          )}
        </Collapse>
      </DialogContent>

      <DialogActions sx={{ p: 1.5, borderTop: `1px solid ${COLORS.borderColor}` }}>
        <Button
          size="small"
          variant="outlined"
          onClick={() => onOverlayToChart?.(event.feature_id)}
          sx={{
            fontSize: 12,
            textTransform: 'none',
            borderColor: COLORS.borderColor,
            color: COLORS.textSecondary,
          }}
        >
          叠加到K线
        </Button>
        <Button
          size="small"
          variant="outlined"
          onClick={() => onLocateKLine?.(event.time_key)}
          sx={{
            fontSize: 12,
            textTransform: 'none',
            borderColor: COLORS.accentPrimary,
            color: COLORS.accentPrimary,
          }}
        >
          定位到K线
        </Button>
        <Button
          size="small"
          variant="contained"
          onClick={onClose}
          sx={{
            fontSize: 12,
            textTransform: 'none',
            bgcolor: COLORS.accentPrimary,
          }}
        >
          关闭
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function SectionTitle({ children }: { children: React.ReactNode }) {
  return (
    <Typography
      sx={{
        fontSize: 11,
        fontWeight: 600,
        color: COLORS.textSecondary,
        mb: 0.75,
        letterSpacing: 0.5,
        textTransform: 'uppercase',
      }}
    >
      {children}
    </Typography>
  );
}

function DataRow({
  label,
  value,
  valueColor,
  copyable,
}: {
  label: string;
  value: string | number;
  valueColor?: string;
  copyable?: boolean;
}) {
  return (
    <Stack
      direction="row"
      alignItems="center"
      justifyContent="space-between"
      sx={{ py: 0.25 }}
    >
      <Typography sx={{ fontSize: 11, color: COLORS.textMuted }}>{label}</Typography>
      <Stack direction="row" alignItems="center" spacing={0.5}>
        <Typography
          sx={{
            fontSize: 12,
            fontFamily: 'monospace',
            color: valueColor || COLORS.textPrimary,
            fontWeight: 500,
          }}
        >
          {value}
        </Typography>
        {copyable && (
          <IconButton
            size="small"
            onClick={() => copyText(String(value))}
            sx={{ color: COLORS.textMuted, p: 0.25 }}
          >
            <ContentCopyIcon sx={{ fontSize: 12 }} />
          </IconButton>
        )}
      </Stack>
    </Stack>
  );
}
