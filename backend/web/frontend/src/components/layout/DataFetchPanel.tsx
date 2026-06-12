/**
 * DataFetchPanel - One-click data fetch for current stock.
 * Displays fetch progress, last fetch time, data count, and K-line period info.
 */

import { useState, useCallback, useMemo } from 'react';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import Checkbox from '@mui/material/Checkbox';
import FormControlLabel from '@mui/material/FormControlLabel';
import LinearProgress from '@mui/material/LinearProgress';
import Typography from '@mui/material/Typography';
import TextField from '@mui/material/TextField';
import Chip from '@mui/material/Chip';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import ErrorIcon from '@mui/icons-material/Error';
import CancelIcon from '@mui/icons-material/Cancel';
import RefreshIcon from '@mui/icons-material/Refresh';
import { useQueryClient } from '@tanstack/react-query';
import { COLORS } from '@/config/constants';
import { useStockStore } from '@/stores/useStockStore';
import { useAppStore } from '@/stores/useAppStore';
import { klineService } from '@/services/klineService';

type FetchStatus = 'idle' | 'fetching' | 'success' | 'error';

interface PeriodOption {
  key: string;    // backend kline type like "K_DAY"
  label: string;  // display label like "日线"
  value: string;  // frontend period like "day"
}

const PERIOD_OPTIONS: PeriodOption[] = [
  { key: 'K_DAY', label: '日线', value: 'day' },
  { key: 'K_WEEK', label: '周线', value: 'week' },
  { key: 'K_MON', label: '月线', value: 'month' },
  { key: 'K_QUARTER', label: '季线', value: 'quarter' },
  { key: 'K_YEAR', label: '年线', value: 'year' },
  { key: 'K_120M', label: '120分钟', value: '120m' },
  { key: 'K_60M', label: '60分钟', value: '60m' },
  { key: 'K_30M', label: '30分钟', value: '30m' },
  { key: 'K_15M', label: '15分钟', value: '15m' },
  { key: 'K_10M', label: '10分钟', value: '10m' },
  { key: 'K_5M', label: '5分钟', value: '5m' },
  { key: 'K_3M', label: '3分钟', value: '3m' },
  { key: 'K_1M', label: '1分钟', value: '1m' },
];

function getDefaultDate(): string {
  const d = new Date();
  d.setFullYear(d.getFullYear() - 1);
  return d.toISOString().slice(0, 10);
}

function getTodayDate(): string {
  return new Date().toISOString().slice(0, 10);
}

export default function DataFetchPanel() {
  const currentStock = useStockStore((s) => s.currentStock);
  const queryClient = useQueryClient();

  // Selected periods (default: day, week, month)
  const [selectedPeriods, setSelectedPeriods] = useState<Set<string>>(
    new Set(['K_DAY', 'K_WEEK', 'K_MON'])
  );

  // Date range
  const [startDate, setStartDate] = useState(getDefaultDate);
  const [endDate, setEndDate] = useState(getTodayDate);

  // Force re-fetch
  const [forceRefresh, setForceRefresh] = useState(false);

  // Fetch state
  const [status, setStatus] = useState<FetchStatus>('idle');
  const [results, setResults] = useState<Record<string, { count: number; status: string }> | null>(null);
  const [errorMsg, setErrorMsg] = useState('');

  // Real WS progress from store
  const wsProgress = useAppStore((s) => s.progressPercent);
  const wsMessage = useAppStore((s) => s.progressMessage);

  const togglePeriod = useCallback((key: string) => {
    setSelectedPeriods((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }, []);

  const selectAll = useCallback(() => {
    setSelectedPeriods(new Set(PERIOD_OPTIONS.map((p) => p.key)));
  }, []);

  const selectNone = useCallback(() => {
    setSelectedPeriods(new Set());
  }, []);

  const handleFetch = useCallback(async () => {
    if (!currentStock || status === 'fetching') return;
    if (selectedPeriods.size === 0) {
      setErrorMsg('请至少选择一个K线周期');
      return;
    }

    setStatus('fetching');
    setErrorMsg('');
    setResults(null);

    try {
      const result = await klineService.fetchStockWithOptions({
        code: currentStock,
        klineTypes: Array.from(selectedPeriods),
        start: startDate,
        end: endDate,
        force: forceRefresh,
      });

      if (result.success) {
        setResults(result.data || null);
        setStatus('success');
        // Invalidate kline query cache so the chart refreshes with new data
        if (currentStock) {
          queryClient.invalidateQueries({ queryKey: ['kline', currentStock] });
        }
      } else {
        setErrorMsg(result.error || '拉取失败');
        setStatus('error');
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : '拉取失败');
      setStatus('error');
    }
  }, [currentStock, selectedPeriods, startDate, endDate, forceRefresh, status, queryClient]);

  // Compute summary counts
  const summary = useMemo(() => {
    if (!results) return null;
    let success = 0, failed = 0, skipped = 0;
    for (const v of Object.values(results)) {
      if (v.status === 'success') success++;
      else if (v.status === 'skipped') skipped++;
      else failed++;
    }
    return { success, failed, skipped };
  }, [results]);

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      {/* Period selection */}
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
        <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, fontWeight: 500 }}>
            K线周期
          </Typography>
          <Box sx={{ display: 'flex', gap: 0.5 }}>
            <Chip label="全选" size="small" onClick={selectAll}
              sx={{ height: 18, fontSize: 10, cursor: 'pointer' }} />
            <Chip label="清除" size="small" onClick={selectNone}
              sx={{ height: 18, fontSize: 10, cursor: 'pointer' }} />
          </Box>
        </Box>
        <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.25 }}>
          {PERIOD_OPTIONS.map((p) => (
            <FormControlLabel
              key={p.key}
              control={
                <Checkbox
                  checked={selectedPeriods.has(p.key)}
                  onChange={() => togglePeriod(p.key)}
                  size="small"
                  sx={{ p: 0.25, '& .MuiSvgIcon-root': { fontSize: 14 } }}
                />
              }
              label={<Typography sx={{ fontSize: 10 }}>{p.label}</Typography>}
              sx={{ ml: 0, mr: 0.5, gap: 0 }}
            />
          ))}
        </Box>
      </Box>

      {/* Date range */}
      <Box sx={{ display: 'flex', gap: 1, alignItems: 'center' }}>
        <TextField
          type="date"
          size="small"
          value={startDate}
          onChange={(e) => setStartDate(e.target.value)}
          InputLabelProps={{ shrink: true }}
          label="开始日期"
          sx={{ flex: 1, '& .MuiInputBase-input': { fontSize: 11, py: 0.5 }, '& .MuiInputLabel-root': { fontSize: 10 } }}
        />
        <TextField
          type="date"
          size="small"
          value={endDate}
          onChange={(e) => setEndDate(e.target.value)}
          InputLabelProps={{ shrink: true }}
          label="结束日期"
          sx={{ flex: 1, '& .MuiInputBase-input': { fontSize: 11, py: 0.5 }, '& .MuiInputLabel-root': { fontSize: 10 } }}
        />
      </Box>

      {/* Force refresh option */}
      <FormControlLabel
        control={
          <Checkbox
            checked={forceRefresh}
            onChange={(e) => setForceRefresh(e.target.checked)}
            size="small"
            sx={{ p: 0.25, '& .MuiSvgIcon-root': { fontSize: 14 } }}
          />
        }
        label={<Typography sx={{ fontSize: 10 }}>强制刷新（忽略已有缓存）</Typography>}
        sx={{ ml: 0 }}
      />

      {/* Fetch button */}
      <Button
        fullWidth
        variant="contained"
        size="medium"
        startIcon={status === 'fetching' ? <CancelIcon sx={{ fontSize: 18 }} /> : <RefreshIcon sx={{ fontSize: 18 }} />}
        onClick={status === 'fetching' ? () => setStatus('idle') : handleFetch}
        disabled={!currentStock && status !== 'fetching'}
        sx={{
          py: 1,
          fontSize: 13,
          textTransform: 'none',
          fontWeight: 600,
          bgcolor: status === 'fetching' ? COLORS.colorUp : COLORS.accentPrimary,
          '&:hover': { bgcolor: status === 'fetching' ? `${COLORS.colorUp}dd` : `${COLORS.accentPrimary}dd` },
          '&.Mui-disabled': { bgcolor: `${COLORS.accentPrimary}40`, color: COLORS.textMuted },
        }}
      >
        {status === 'fetching' ? '取消' : '一键拉取数据'}
      </Button>

      {/* Progress bar (real WS progress or indeterminate) */}
      {status === 'fetching' && (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
          <LinearProgress
            variant={wsProgress > 0 ? 'determinate' : 'indeterminate'}
            value={wsProgress || 0}
            sx={{
              height: 4,
              borderRadius: 2,
              bgcolor: COLORS.bgCard,
              '& .MuiLinearProgress-bar': { bgcolor: COLORS.accentPrimary, borderRadius: 2 },
            }}
          />
          <Typography sx={{ fontSize: 10, color: COLORS.textMuted, textAlign: 'center' }}>
            {wsMessage || `正在拉取 ${currentStock} 数据...`}
          </Typography>
        </Box>
      )}

      {/* Results */}
      {status === 'success' && summary && (
        <Box sx={{ p: 1.25, borderRadius: 1, bgcolor: `${COLORS.colorDown}10`, border: `1px solid ${COLORS.colorDown}30` }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, mb: 0.5 }}>
            <CheckCircleIcon sx={{ fontSize: 14, color: COLORS.colorDown }} />
            <Typography sx={{ fontSize: 11, color: COLORS.colorDown, fontWeight: 500 }}>
              拉取完成: {summary.success} 成功{summary.failed > 0 ? `, ${summary.failed} 失败` : ''}{summary.skipped > 0 ? `, ${summary.skipped} 跳过` : ''}
            </Typography>
          </Box>
          {/* Per-period detail */}
          {results && (
            <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.5 }}>
              {Object.entries(results).map(([ktype, info]) => {
                const period = PERIOD_OPTIONS.find((p) => p.key === ktype);
                const isSuccess = info.status === 'success';
                const isSkipped = info.status === 'skipped';
                return (
                  <Chip
                    key={ktype}
                    label={`${period?.label ?? ktype}: ${isSkipped ? '已跳过' : `${info.count}条`}`}
                    size="small"
                    sx={{
                      height: 20,
                      fontSize: 10,
                      bgcolor: isSkipped ? COLORS.bgCard : isSuccess ? `${COLORS.colorDown}20` : `${COLORS.colorUp}20`,
                      color: isSkipped ? COLORS.textMuted : isSuccess ? COLORS.colorDown : COLORS.colorUp,
                    }}
                  />
                );
              })}
            </Box>
          )}
        </Box>
      )}

      {/* Error */}
      {status === 'error' && (
        <Box sx={{ p: 1.25, borderRadius: 1, bgcolor: `${COLORS.colorUp}10`, border: `1px solid ${COLORS.colorUp}30` }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
            <ErrorIcon sx={{ fontSize: 14, color: COLORS.colorUp }} />
            <Typography sx={{ fontSize: 11, color: COLORS.colorUp, fontWeight: 500 }}>
              {errorMsg || '拉取失败'}
            </Typography>
          </Box>
        </Box>
      )}

      {/* Idle info */}
      {status === 'idle' && currentStock && (
        <Typography sx={{ fontSize: 10, color: COLORS.textMuted, textAlign: 'center' }}>
          当前: {currentStock} | 已选 {selectedPeriods.size} 个周期
        </Typography>
      )}
    </Box>
  );
}
