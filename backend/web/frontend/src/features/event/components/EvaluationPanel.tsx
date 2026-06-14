/**
 * EvaluationPanel - 评测矩阵面板（消费端 UI 模块 ⑦）
 *
 * 位置：中栏下方 Tab 的 `evaluation` 路由
 * 数据源：event_evaluation 表
 * 数据流：evaluationService.listEvaluations → useEvaluationStore → EvaluationMatrix
 *
 * 布局：
 * - 顶部工具栏：标题 + 排序 + 方向过滤 + 刷新
 * - 矩阵主体：行=信号, 列=持有期
 * - 每格：胜率 + 均收益 + 样本数
 * - 点击格：打开 EventTraceDialog
 */

import { useEffect, useState } from 'react';
import {
  Box,
  Typography,
  ToggleButton,
  ToggleButtonGroup,
  IconButton,
  Tooltip,
  CircularProgress,
  Alert,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Paper,
  Chip,
} from '@mui/material';
import RefreshIcon from '@mui/icons-material/Refresh';
import { COLORS } from '@/config/constants';
import { useEvaluationStore } from '@/stores/useEvaluationStore';
import { useStockStore } from '@/stores/useStockStore';
import { useEventStore } from '@/stores/useEventStore';
import { evaluationService } from '@/services/evaluationService';
import EventTraceDialog from '@/components/common/EventTraceDialog';
import type { FactorEvent } from '@/types/event';
import type {
  EvaluationSortBy,
  EvaluationDirectionFilter,
  HoldPeriodEvaluation,
  EvaluationMatrixCell,
} from '@/types/evaluation';
import { eventService } from '@/services/eventService';

export default function EvaluationPanel() {
  const currentStock = useStockStore((s) => s.currentStock);
  const currentStockInfo = useStockStore((s) => s.currentStockInfo);
  const currentKlineType = useStockStore((s) => s.currentKlineType);
  const currentCode = currentStockInfo?.code || currentStock || '';

  const matrix = useEvaluationStore((s) => s.matrix);
  const rows = useEvaluationStore((s) => s.rows);
  const loading = useEvaluationStore((s) => s.loading);
  const error = useEvaluationStore((s) => s.error);
  const setRows = useEvaluationStore((s) => s.setRows);
  const setLoading = useEvaluationStore((s) => s.setLoading);
  const setError = useEvaluationStore((s) => s.setError);
  const sortBy = useEvaluationStore((s) => s.sortBy);
  const setSortBy = useEvaluationStore((s) => s.setSortBy);
  const directionFilter = useEvaluationStore((s) => s.directionFilter);
  const setDirectionFilter = useEvaluationStore((s) => s.setDirectionFilter);
  const setContext = useEvaluationStore((s) => s.setContext);

  // 弹窗
  const [traceEvent, setTraceEvent] = useState<FactorEvent | null>(null);

  useEffect(() => {
    setContext(currentCode, currentKlineType as never);
    if (!currentCode) return;
    setLoading(true);
    evaluationService
      .listEvaluations({ code: currentCode, kline_type: currentKlineType as never })
      .then((resp) => {
        setRows(resp.subtypes);
      })
      .catch((e) => {
        setError((e as Error).message);
      })
      .finally(() => {
        setLoading(false);
      });
  }, [currentCode, currentKlineType, setContext, setRows, setLoading, setError]);

  const handleRefresh = () => {
    if (!currentCode) return;
    setLoading(true);
    evaluationService
      .listEvaluations({ code: currentCode, kline_type: currentKlineType as never })
      .then((resp) => setRows(resp.subtypes))
      .catch((e) => setError((e as Error).message))
      .finally(() => setLoading(false));
  };

  const handleCellClick = async (row: { feature_id: string; sub_type: string }) => {
    // 拉一条示例事件
    try {
      const resp = await eventService.listEvents({
        code: currentCode,
        kline_type: currentKlineType as never,
        feature_id: row.feature_id as never,
        sub_type: row.sub_type,
        limit: 1,
      });
      if (resp.events.length > 0) {
        setTraceEvent(resp.events[0]);
      } else {
        // 没事件记录时，构造一个虚拟事件
        setTraceEvent({
          id: 0,
          code: currentCode,
          kline_type: currentKlineType as never,
          feature_id: row.feature_id as never,
          sub_type: row.sub_type,
          direction: 0,
          params_hash: '',
          time_key: '-',
          trigger_price: null,
          factor_values: {},
        });
      }
    } catch (e) {
      console.error(e);
    }
  };

  if (!currentCode) {
    return (
      <Box sx={{ p: 2 }}>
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
        <Box sx={{ flex: 1, minWidth: 120 }}>
          <Typography sx={{ fontSize: 13, fontWeight: 600, color: COLORS.textPrimary }}>
            信号评测
          </Typography>
          <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
            {currentCode} · {currentKlineType} · {rows.length} 个信号
          </Typography>
        </Box>

        {/* 排序 */}
        <ToggleButtonGroup
          size="small"
          value={sortBy}
          exclusive
          onChange={(_, v) => v && setSortBy(v as EvaluationSortBy)}
          sx={{
            '& .MuiToggleButton-root': {
              fontSize: 11,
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
          <ToggleButton value="win_rate">按胜率</ToggleButton>
          <ToggleButton value="sample_size">按事件数</ToggleButton>
          <ToggleButton value="avg_return">按均收益</ToggleButton>
        </ToggleButtonGroup>

        {/* 方向过滤 */}
        <ToggleButtonGroup
          size="small"
          value={directionFilter}
          exclusive
          onChange={(_, v) => v && setDirectionFilter(v as EvaluationDirectionFilter)}
          sx={{
            '& .MuiToggleButton-root': {
              fontSize: 11,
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
          <ToggleButton value="all">全部</ToggleButton>
          <ToggleButton value="long">仅多</ToggleButton>
          <ToggleButton value="short">仅空</ToggleButton>
        </ToggleButtonGroup>

        <Tooltip title="刷新">
          <IconButton size="small" onClick={handleRefresh} sx={{ color: COLORS.textSecondary }}>
            <RefreshIcon sx={{ fontSize: 16 }} />
          </IconButton>
        </Tooltip>
      </Box>

      {/* 错误条 */}
      {error && (
        <Alert severity="error" sx={{ m: 1, fontSize: 11 }}>
          {error}
        </Alert>
      )}

      {/* 矩阵主体 */}
      <Box sx={{ flex: 1, overflow: 'auto', p: 1.5 }}>
        {loading ? (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}>
            <CircularProgress size={20} />
          </Box>
        ) : !matrix || matrix.rows.length === 0 ? (
          <Box sx={{ p: 3, textAlign: 'center' }}>
            <Typography sx={{ fontSize: 12, color: COLORS.textMuted }}>
              暂无评测数据。请先在"信号订阅"面板保存订阅，触发预计算后再来查看。
            </Typography>
          </Box>
        ) : (
          <EvaluationMatrixTable matrix={matrix} onCellClick={handleCellClick} />
        )}
      </Box>

      <EventTraceDialog
        event={traceEvent}
        onClose={() => setTraceEvent(null)}
      />
    </Box>
  );
}

function EvaluationMatrixTable({
  matrix,
  onCellClick,
}: {
  matrix: NonNullable<ReturnType<typeof useEvaluationStore.getState>['matrix']>;
  onCellClick: (row: { feature_id: string; sub_type: string }, cell: EvaluationMatrixCell) => void;
}) {
  return (
    <TableContainer component={Paper} sx={{ bgcolor: COLORS.bgPaper }}>
      <Table size="small" stickyHeader>
        <TableHead>
          <TableRow>
            <TableCell
              sx={{
                fontSize: 11,
                color: COLORS.textSecondary,
                bgcolor: COLORS.bgDefault,
                fontWeight: 600,
                minWidth: 140,
              }}
            >
              信号
            </TableCell>
            {matrix.hold_periods.map((hp) => (
              <TableCell
                key={hp}
                align="center"
                sx={{
                  fontSize: 11,
                  color: COLORS.textSecondary,
                  bgcolor: COLORS.bgDefault,
                  fontWeight: 600,
                  minWidth: 90,
                }}
              >
                {hp}日
              </TableCell>
            ))}
          </TableRow>
        </TableHead>
        <TableBody>
          {matrix.rows.map((row) => (
            <TableRow key={`${row.feature_id}_${row.sub_type}`} hover>
              <TableCell sx={{ py: 0.75 }}>
                <Typography sx={{ fontSize: 12, color: COLORS.textPrimary, fontWeight: 500 }}>
                  {row.name_zh}
                </Typography>
                <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
                  {row.sub_type}
                </Typography>
              </TableCell>
              {row.cells.map((cell) => (
                <TableCell
                  key={cell.hold_period}
                  align="center"
                  sx={{ py: 0.5, cursor: 'pointer' }}
                  onClick={() => onCellClick(row, cell)}
                >
                  <CellDisplay cell={cell} />
                </TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  );
}

function CellDisplay({ cell }: { cell: EvaluationMatrixCell }) {
  if (cell.is_insufficient) {
    return (
      <Tooltip title="样本不足（< 5）">
        <Typography sx={{ fontSize: 12, color: COLORS.textMuted }}>—</Typography>
      </Tooltip>
    );
  }
  if (cell.win_rate == null) {
    return (
      <Typography sx={{ fontSize: 12, color: COLORS.textMuted }}>—</Typography>
    );
  }
  const isUp = cell.win_rate >= 50;
  const color = isUp ? COLORS.colorUp : COLORS.colorDown;
  return (
    <Box>
      <Typography sx={{ fontSize: 13, fontWeight: 600, color, fontFamily: 'monospace' }}>
        {cell.win_rate.toFixed(0)}%
      </Typography>
      <Typography sx={{ fontSize: 10, color: cell.avg_return && cell.avg_return > 0 ? COLORS.colorUp : COLORS.colorDown, fontFamily: 'monospace' }}>
        {cell.avg_return != null
          ? `${cell.avg_return > 0 ? '+' : ''}${cell.avg_return.toFixed(2)}%`
          : '-'}
      </Typography>
      <Typography sx={{ fontSize: 9, color: COLORS.textMuted }}>
        n={cell.sample_size}
      </Typography>
    </Box>
  );
}
