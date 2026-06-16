/**
 * DataFetchPanel - One-click data fetch for current stock + global fetch all stocks.
 *
 * Features:
 *   - Per-stock fetch: fetch selected K-line periods for the current stock
 *   - Global fetch: fetch selected K-line periods for ALL stocks in the database
 *   - Long-period types (week/month/quarter/year) auto-fetch full history
 *   - Quick date presets (1月/3月/6月/1年/全部)
 *   - Real-time WS progress showing stock code + ktype
 *   - Cancel support for global fetch
 */

import { useState, useCallback, useMemo, useRef, useEffect } from 'react';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import Checkbox from '@mui/material/Checkbox';
import FormControlLabel from '@mui/material/FormControlLabel';
import LinearProgress from '@mui/material/LinearProgress';
import Typography from '@mui/material/Typography';
import TextField from '@mui/material/TextField';
import Chip from '@mui/material/Chip';
import Divider from '@mui/material/Divider';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import ErrorIcon from '@mui/icons-material/Error';
import CancelIcon from '@mui/icons-material/Cancel';
import RefreshIcon from '@mui/icons-material/Refresh';
import StorageIcon from '@mui/icons-material/Storage';
import { useQueryClient } from '@tanstack/react-query';
import { COLORS } from '@/config/constants';
import { useStockStore } from '@/stores/useStockStore';
import { useAppStore } from '@/stores/useAppStore';
import { useWebSocket } from '@/hooks/useWebSocket';
import {
  fetchSingleStockApiFetchStockPost,
  fetchAllStocksApiFetchAllPost,
  cancelFetchApiFetchCancelPost,
} from '@/api/generated';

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

/** Long-period types: small data volume, always fetch full history */
const LONG_PERIOD_KEYS = new Set(['K_WEEK', 'K_MON', 'K_QUARTER', 'K_YEAR']);

/** Quick date presets for the date picker */
const DATE_PRESETS = [
  { label: '1月', days: 30 },
  { label: '3月', days: 90 },
  { label: '6月', days: 180 },
  { label: '1年', days: 365 },
  { label: '3年', days: 1095 },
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
  const { subscribeByTaskId } = useWebSocket();

  // Selected periods (default: day, week, month) — long-period types always included
  const [selectedPeriods, setSelectedPeriods] = useState<Set<string>>(
    new Set(['K_DAY', 'K_WEEK', 'K_MON'])
  );

  // Date range
  const [startDate, setStartDate] = useState(getDefaultDate);
  const [endDate, setEndDate] = useState(getTodayDate);

  // Force re-fetch
  const [forceRefresh, setForceRefresh] = useState(false);

  // Per-stock fetch state
  const [status, setStatus] = useState<FetchStatus>('idle');
  const [results, setResults] = useState<Record<string, { count: number; status: string }> | null>(null);
  const [errorMsg, setErrorMsg] = useState('');

  // Global fetch state
  const [globalStatus, setGlobalStatus] = useState<FetchStatus>('idle');
  const [globalProgress, setGlobalProgress] = useState(0);
  const [globalMessage, setGlobalMessage] = useState('');

  // Real WS progress from store (for per-stock fetch)
  const wsProgress = useAppStore((s) => s.progressPercent);
  const wsMessage = useAppStore((s) => s.progressMessage);

  // Ref to track unsub function for global fetch
  const globalUnsubRef = useRef<(() => void) | null>(null);

  // Cleanup subscription on unmount
  useEffect(() => {
    return () => {
      globalUnsubRef.current?.();
    };
  }, []);

  const togglePeriod = useCallback((key: string) => {
    // Long-period types are always included (full history, small data) — cannot be toggled off
    if (LONG_PERIOD_KEYS.has(key)) return;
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
    // Long-period types always remain selected
    setSelectedPeriods(new Set([...LONG_PERIOD_KEYS]));
  }, []);

  // Always include long-period types in any fetch
  const effectivePeriods = useMemo(() => {
    const merged = new Set(selectedPeriods);
    for (const lp of LONG_PERIOD_KEYS) merged.add(lp);
    return merged;
  }, [selectedPeriods]);

  /** Quick date preset handler */
  const applyDatePreset = useCallback((days: number) => {
    const today = new Date();
    const start = new Date();
    start.setDate(today.getDate() - days);
    setStartDate(start.toISOString().slice(0, 10));
    setEndDate(today.toISOString().slice(0, 10));
  }, []);

  // Check if ALL user-selectable periods are deselected (only long-period types remain)
  const allLongPeriod = useMemo(() => {
    const userSelectable = [...selectedPeriods].filter((k) => !LONG_PERIOD_KEYS.has(k));
    return userSelectable.length === 0;
  }, [selectedPeriods]);

  // ── Per-stock fetch ─────────────────────────────────────────────────────
  const handleFetch = useCallback(async () => {
    if (!currentStock || status === 'fetching') return;
    // effectivePeriods always includes long-period types
    const periods = effectivePeriods;

    setStatus('fetching');
    setErrorMsg('');
    setResults(null);

    try {
      const useDateRange = !allLongPeriod;
      // 或val 函数式调用 (POST /api/fetch_stock)
      const data = await fetchSingleStockApiFetchStockPost({
        code: currentStock,
        klineTypes: Array.from(periods),
        kline_types: Array.from(periods),
        ...(useDateRange ? { start: startDate, end: endDate } : {}),
        force: forceRefresh,
      });
      const result = { success: true, data: data as unknown as Record<string, { count: number; status: string }> };

      if (result.success) {
        setResults(result.data || null);
        setStatus('success');
        // Invalidate kline query cache so the chart refreshes with new data
        if (currentStock) {
          queryClient.invalidateQueries({ queryKey: ['kline', currentStock] });
        }
      } else {
        setErrorMsg('拉取失败');
        setStatus('error');
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : '拉取失败');
      setStatus('error');
    }
  }, [currentStock, effectivePeriods, startDate, endDate, forceRefresh, status, queryClient, allLongPeriod]);

  // ── Global fetch all stocks ─────────────────────────────────────────────
  const handleFetchAll = useCallback(async () => {
    if (globalStatus === 'fetching') {
      // Cancel running fetch
      try { await cancelFetchApiFetchCancelPost(); } catch { /* ignore */ }
      setGlobalStatus('idle');
      setGlobalMessage('已取消');
      globalUnsubRef.current?.();
      return;
    }
    if (effectivePeriods.size === 0) {
      setErrorMsg('请至少选择一个K线周期');
      return;
    }

    setGlobalStatus('fetching');
    setGlobalProgress(0);
    setGlobalMessage('正在启动全局拉取...');
    setErrorMsg('');

    // Subscribe to background task progress events
    globalUnsubRef.current?.();
    const unsub = subscribeByTaskId('data_fetch', (data) => {
      const progress = data as { status?: string; detail?: string; progress?: number; total?: number; current?: number };
      if (progress.detail) {
        setGlobalMessage(progress.detail);
      }
      if (progress.current !== undefined && progress.total) {
        setGlobalProgress(Math.round((progress.current / progress.total) * 100));
      }
      if (progress.status === 'done') {
        setGlobalStatus('success');
        setGlobalMessage(progress.detail || '全局拉取完成');
        setGlobalProgress(100);
        // Invalidate all kline caches
        queryClient.invalidateQueries({ queryKey: ['kline'] });
        unsub();
      } else if (progress.status === 'error' || progress.status === 'cancelled') {
        setGlobalStatus(progress.status === 'cancelled' ? 'idle' : 'error');
        setGlobalMessage(progress.detail || (progress.status === 'cancelled' ? '已取消' : '全局拉取失败'));
        unsub();
      }
    });
    globalUnsubRef.current = unsub;

    try {
      const useDateRange = !allLongPeriod;
      // 或val 函数式调用 (POST /api/fetch_all)
      await fetchAllStocksApiFetchAllPost({
        klineTypes: Array.from(effectivePeriods),
        kline_types: Array.from(effectivePeriods),
        ...(useDateRange ? { start: startDate, end: endDate } : {}),
        force: forceRefresh,
      });
    } catch (err) {
      setGlobalStatus('error');
      setGlobalMessage(err instanceof Error ? err.message : '全局拉取失败');
      unsub();
    }
  }, [globalStatus, effectivePeriods, startDate, endDate, forceRefresh, subscribeByTaskId, queryClient, allLongPeriod]);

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

  const isAnyFetching = status === 'fetching' || globalStatus === 'fetching';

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
                  checked={LONG_PERIOD_KEYS.has(p.key) || selectedPeriods.has(p.key)}
                  onChange={() => togglePeriod(p.key)}
                  size="small"
                  disabled={isAnyFetching || LONG_PERIOD_KEYS.has(p.key)}
                  sx={{
                    p: 0.25,
                    '& .MuiSvgIcon-root': { fontSize: 14 },
                    ...(LONG_PERIOD_KEYS.has(p.key) ? { opacity: 0.5 } : {}),
                  }}
                />
              }
              label={
                <Typography sx={{
                  fontSize: 10,
                  ...(LONG_PERIOD_KEYS.has(p.key) ? { color: COLORS.textMuted, fontStyle: 'italic' } : {}),
                }}>
                  {p.label}{LONG_PERIOD_KEYS.has(p.key) ? ' (全量)' : ''}
                </Typography>
              }
              sx={{ ml: 0, mr: 0.5, gap: 0 }}
            />
          ))}
        </Box>
      </Box>

      {/* Date range — disabled for long-period types (auto full-history) */}
      <Box sx={{ display: 'flex', gap: 1, alignItems: 'center' }}>
        <TextField
          type="date"
          size="small"
          value={startDate}
          onChange={(e) => setStartDate(e.target.value)}
          disabled={allLongPeriod || isAnyFetching}
          InputLabelProps={{ shrink: true }}
          label="开始日期"
          sx={{ flex: 1, '& .MuiInputBase-input': { fontSize: 11, py: 0.5 }, '& .MuiInputLabel-root': { fontSize: 10 } }}
        />
        <TextField
          type="date"
          size="small"
          value={endDate}
          onChange={(e) => setEndDate(e.target.value)}
          disabled={allLongPeriod || isAnyFetching}
          InputLabelProps={{ shrink: true }}
          label="结束日期"
          sx={{ flex: 1, '& .MuiInputBase-input': { fontSize: 11, py: 0.5 }, '& .MuiInputLabel-root': { fontSize: 10 } }}
        />
      </Box>

      {/* Quick date presets */}
      {!allLongPeriod && (
        <Box sx={{ display: 'flex', gap: 0.5, mt: -0.5 }}>
          {DATE_PRESETS.map((preset) => (
            <Chip
              key={preset.label}
              label={preset.label}
              size="small"
              onClick={() => applyDatePreset(preset.days)}
              disabled={isAnyFetching}
              variant="outlined"
              sx={{
                height: 20,
                fontSize: 10,
                borderColor: COLORS.borderColor,
                color: COLORS.textSecondary,
                '&:hover': { bgcolor: `${COLORS.accentPrimary}20`, borderColor: COLORS.accentPrimary },
              }}
            />
          ))}
        </Box>
      )}

      {allLongPeriod && (
        <Typography sx={{ fontSize: 10, color: COLORS.accentPrimary, mt: -0.5 }}>
          周/月/季/年线数据量小，自动全量拉取历史数据
        </Typography>
      )}

      {/* Force refresh option */}
      <FormControlLabel
        control={
          <Checkbox
            checked={forceRefresh}
            onChange={(e) => setForceRefresh(e.target.checked)}
            size="small"
            disabled={isAnyFetching}
            sx={{ p: 0.25, '& .MuiSvgIcon-root': { fontSize: 14 } }}
          />
        }
        label={<Typography sx={{ fontSize: 10 }}>强制刷新（忽略已有缓存）</Typography>}
        sx={{ ml: 0 }}
      />

      {/* Per-stock fetch button */}
      <Button
        fullWidth
        variant="contained"
        size="medium"
        startIcon={<RefreshIcon sx={{ fontSize: 18 }} />}
        onClick={handleFetch}
        disabled={!currentStock || isAnyFetching}
        sx={{
          py: 1,
          fontSize: 13,
          textTransform: 'none',
          fontWeight: 600,
          bgcolor: COLORS.accentPrimary,
          '&:hover': { bgcolor: `${COLORS.accentPrimary}dd` },
          '&.Mui-disabled': { bgcolor: `${COLORS.accentPrimary}40`, color: COLORS.textMuted },
        }}
      >
        一键拉取当前 ({currentStock || '未选择'})
      </Button>

      {/* Per-stock progress */}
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

      {/* Per-stock results */}
      {status === 'success' && summary && (
        <Box sx={{ p: 1.25, borderRadius: 1, bgcolor: `${COLORS.colorDown}10`, border: `1px solid ${COLORS.colorDown}30` }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, mb: 0.5 }}>
            <CheckCircleIcon sx={{ fontSize: 14, color: COLORS.colorDown }} />
            <Typography sx={{ fontSize: 11, color: COLORS.colorDown, fontWeight: 500 }}>
              拉取完成: {summary.success} 成功{summary.failed > 0 ? `, ${summary.failed} 失败` : ''}{summary.skipped > 0 ? `, ${summary.skipped} 跳过` : ''}
            </Typography>
          </Box>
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

      {/* Per-stock error */}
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

      <Divider sx={{ borderColor: COLORS.borderColor }} />

      {/* Global fetch all stocks button */}
      <Button
        fullWidth
        variant="outlined"
        size="medium"
        startIcon={globalStatus === 'fetching' ? <CancelIcon sx={{ fontSize: 18 }} /> : <StorageIcon sx={{ fontSize: 18 }} />}
        onClick={handleFetchAll}
        disabled={effectivePeriods.size === 0 && globalStatus !== 'fetching'}
        sx={{
          py: 1,
          fontSize: 13,
          textTransform: 'none',
          fontWeight: 600,
          borderColor: globalStatus === 'fetching' ? COLORS.colorUp : COLORS.accentPrimary,
          color: globalStatus === 'fetching' ? COLORS.colorUp : COLORS.accentPrimary,
          '&:hover': {
            borderColor: globalStatus === 'fetching' ? `${COLORS.colorUp}dd` : `${COLORS.accentPrimary}dd`,
            bgcolor: `${COLORS.accentPrimary}10`,
          },
          '&.Mui-disabled': { borderColor: `${COLORS.accentPrimary}40`, color: COLORS.textMuted },
        }}
      >
        {globalStatus === 'fetching' ? '取消全局拉取' : '一键拉取所有股票'}
      </Button>

      {/* Global fetch progress */}
      {globalStatus === 'fetching' && (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
          <LinearProgress
            variant={globalProgress > 0 ? 'determinate' : 'indeterminate'}
            value={globalProgress}
            sx={{
              height: 4,
              borderRadius: 2,
              bgcolor: COLORS.bgCard,
              '& .MuiLinearProgress-bar': { bgcolor: COLORS.accentPrimary, borderRadius: 2 },
            }}
          />
          <Typography sx={{ fontSize: 10, color: COLORS.textSecondary, textAlign: 'center' }}>
            {globalMessage || '正在拉取...'}
          </Typography>
          <Typography sx={{ fontSize: 10, color: COLORS.textMuted, textAlign: 'center' }}>
            {globalProgress}%
          </Typography>
        </Box>
      )}

      {/* Global fetch completion */}
      {globalStatus === 'success' && (
        <Box sx={{ p: 1, borderRadius: 1, bgcolor: `${COLORS.colorDown}10`, border: `1px solid ${COLORS.colorDown}30` }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
            <CheckCircleIcon sx={{ fontSize: 14, color: COLORS.colorDown }} />
            <Typography sx={{ fontSize: 11, color: COLORS.colorDown, fontWeight: 500 }}>
              {globalMessage}
            </Typography>
          </Box>
        </Box>
      )}

      {/* Idle info */}
      {status === 'idle' && globalStatus === 'idle' && currentStock && (
        <Typography sx={{ fontSize: 10, color: COLORS.textMuted, textAlign: 'center' }}>
          当前: {currentStock} | 已选 {effectivePeriods.size} 个周期
        </Typography>
      )}
    </Box>
  );
}
