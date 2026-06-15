/**
 * SignalAlertPanel - Real-time signal alert panel powered by the event engine.
 *
 * Replaces the legacy AlertPanel (which was a static rule-management UI tied
 * to /api/alerts/* CRUD endpoints). This new panel subscribes to the
 * `signal_alert` WebSocket stream through `useEventStore.alertQueue`,
 * so users see live, factor-driven alerts as they fire.
 *
 * Data flow:
 *   WebSocket 'signal_alert' → useEventStore.pushAlert → alertQueue
 *   → SignalAlertPanel renders the most-recent 50 items grouped by stock
 *   → click a row → jumps to the K-line at that time_key
 *
 * Kept here (under features/alert/) for backward compatibility with the
 * FeatureContent lazy-import map; the legacy AlertPanel is preserved as
 * a thin re-export of this new component. When the old CRUD UI is no
 * longer referenced from anywhere it can be deleted outright.
 */

import { useMemo, useCallback } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import Stack from '@mui/material/Stack';
import Chip from '@mui/material/Chip';
import IconButton from '@mui/material/IconButton';
import Tooltip from '@mui/material/Tooltip';
import ClearAllIcon from '@mui/icons-material/ClearAll';
import ShowChartIcon from '@mui/icons-material/ShowChart';
import { COLORS } from '@/config/constants';
import { useEventStore } from '@/stores/useEventStore';
import { useStockStore } from '@/stores/useStockStore';
import { useAppStore } from '@/stores/useAppStore';
import type { SignalAlertData, EventFeatureId } from '@/types/event';

/** Map feature_id to a short Chinese label for the chip. */
const FEATURE_LABEL: Record<EventFeatureId, string> = {
  ma_cross:        'MA 交叉',
  ma_align:        'MA 排列',
  ma_penetrate_3:  'MA 三穿',
  volume_spike:    '放量',
  consecutive:     '连板',
  gap:             '跳空',
  rsi_extreme:     'RSI 极值',
  macd_cross:      'MACD 交叉',
  kdj_cross:       'KDJ 交叉',
  limit_move:      '涨停/跌停',
  breakout_high:   '突破前高',
  boll_break:      'BOLL 突破',
};

/** Per-feature accent color so the panel matches the chart's color band. */
const FEATURE_COLOR: Record<EventFeatureId, string> = {
  ma_cross:        '#22c55e',
  ma_align:        '#22c55e',
  ma_penetrate_3:  '#22c55e',
  volume_spike:    '#f59e0b',
  consecutive:     '#ef4444',
  gap:             '#a855f7',
  rsi_extreme:     '#3b82f6',
  macd_cross:      '#22c55e',
  kdj_cross:       '#22c55e',
  limit_move:      '#ef4444',
  breakout_high:   '#22c55e',
  boll_break:      '#22c55e',
};

/** Best (highest win-rate) holding period summary, used in the row subtitle. */
function pickBestPeriod(evaluations: SignalAlertData['evaluations'] | undefined): string {
  if (!evaluations) return '样本不足';
  const entries = Object.entries(evaluations);
  if (entries.length === 0) return '样本不足';
  const best = entries.reduce((acc, [period, ev]) => {
    if (ev.sample_insufficient) return acc;
    if (!acc || ev.win_rate > acc.win_rate) return { period, win_rate: ev.win_rate };
    return acc;
  }, null as null | { period: string; win_rate: number });
  if (!best) return '样本不足';
  return `${best.period} 胜率 ${(best.win_rate * 100).toFixed(0)}%`;
}

/**
 * Real-time signal-alert panel.
 *
 * Renders the WebSocket-driven alert queue, grouped by stock, and lets the
 * user drill back into the K-line at the exact time_key the signal fired.
 */
export function SignalAlertPanel() {
  const alertQueue = useEventStore((s) => s.alertQueue);
  const clearAlerts = useEventStore((s) => s.clearAlerts);
  const setCurrentStock = useStockStore((s) => s.setCurrentStock);
  const setCurrentPage = useAppStore((s) => s.setCurrentPage);

  // Group by stock code so the user sees a per-stock feed.
  const grouped = useMemo(() => {
    const map = new Map<string, SignalAlertData[]>();
    for (const alert of alertQueue) {
      const list = map.get(alert.code) ?? [];
      list.push(alert);
      map.set(alert.code, list);
    }
    // Sort groups by the freshest alert timestamp desc.
    return Array.from(map.entries())
      .map(([code, alerts]) => ({ code, alerts }))
      .sort((a, b) => {
        const ta = a.alerts[0]?.time_key ?? '';
        const tb = b.alerts[0]?.time_key ?? '';
        return tb.localeCompare(ta);
      });
  }, [alertQueue]);

  /**
   * Click handler: switch the global currentStock + navigate to the
   * K-line module so the user lands on the chart with the event visible.
   */
  const handleLocate = useCallback((alert: SignalAlertData) => {
    setCurrentStock(alert.code);
    setCurrentPage('indicators');
    // TODO: scroll K-line to alert.time_key once chart-relative time-scroll
    // is implemented (currently only "fitContent" auto-zoom is available).
    void useEventStore.getState().focusEvent(null);
  }, [setCurrentStock, setCurrentPage]);

  if (alertQueue.length === 0) {
    return (
      <Box
        sx={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          height: '100%',
          color: COLORS.textMuted,
          gap: 1,
          p: 2,
          textAlign: 'center',
        }}
      >
        <Typography sx={{ fontSize: 13 }}>暂无实时信号</Typography>
        <Typography sx={{ fontSize: 11 }}>
          订阅事件后，命中规则的实时信号会推送到这里
        </Typography>
      </Box>
    );
  }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      <Box
        sx={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          px: 1.5,
          py: 1,
          borderBottom: `1px solid ${COLORS.borderColor}`,
          flexShrink: 0,
        }}
      >
        <Typography sx={{ fontSize: 12, fontWeight: 600 }}>
          实时信号 <Box component="span" sx={{ color: COLORS.textMuted, fontWeight: 400 }}>({alertQueue.length})</Box>
        </Typography>
        <Tooltip title="清空队列">
          <IconButton size="small" onClick={clearAlerts} sx={{ color: COLORS.textMuted }}>
            <ClearAllIcon sx={{ fontSize: 16 }} />
          </IconButton>
        </Tooltip>
      </Box>

      <Box sx={{ flex: 1, overflow: 'auto' }}>
        <Stack spacing={0.5} sx={{ p: 1 }}>
          {grouped.map(({ code, alerts }) => (
            <Box
              key={code}
              sx={{
                borderRadius: 1,
                border: `1px solid ${COLORS.borderColor}`,
                bgcolor: COLORS.bgCard,
                overflow: 'hidden',
              }}
            >
              <Box
                sx={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  px: 1,
                  py: 0.5,
                  bgcolor: `${COLORS.accentPrimary}10`,
                  borderBottom: `1px solid ${COLORS.borderColor}`,
                }}
              >
                <Typography sx={{ fontSize: 11, fontFamily: 'monospace', fontWeight: 600 }}>
                  {code}
                </Typography>
                <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
                  {alerts.length} 条
                </Typography>
              </Box>
              {alerts.map((alert, idx) => {
                const accent = FEATURE_COLOR[alert.feature_id] ?? COLORS.accentPrimary;
                return (
                  <Box
                    key={`${alert.code}_${alert.time_key}_${idx}`}
                    sx={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: 1,
                      px: 1,
                      py: 0.75,
                      borderTop: idx === 0 ? 'none' : `1px solid ${COLORS.borderColor}`,
                      '&:hover': { bgcolor: `${COLORS.accentPrimary}08` },
                    }}
                  >
                    <Box
                      sx={{
                        width: 6,
                        height: 6,
                        borderRadius: '50%',
                        bgcolor: accent,
                        flexShrink: 0,
                      }}
                    />
                    <Box sx={{ flex: 1, minWidth: 0 }}>
                      <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
                        <Chip
                          label={FEATURE_LABEL[alert.feature_id] ?? alert.feature_id}
                          size="small"
                          sx={{
                            height: 18,
                            fontSize: 10,
                            bgcolor: `${accent}22`,
                            color: accent,
                            fontWeight: 600,
                          }}
                        />
                        <Typography
                          sx={{
                            fontSize: 10,
                            color: COLORS.textMuted,
                            fontFamily: 'monospace',
                            flexShrink: 0,
                          }}
                        >
                          {alert.time_key}
                        </Typography>
                      </Box>
                      <Typography
                        sx={{
                          fontSize: 11,
                          color: COLORS.textPrimary,
                          mt: 0.25,
                          whiteSpace: 'nowrap',
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                        }}
                      >
                        {alert.sub_type} · {alert.price.toFixed(2)}
                      </Typography>
                      <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
                        {pickBestPeriod(alert.evaluations)}
                      </Typography>
                    </Box>
                    <Button
                      size="small"
                      startIcon={<ShowChartIcon sx={{ fontSize: 12 }} />}
                      onClick={() => handleLocate(alert)}
                      sx={{ fontSize: 10, minWidth: 0, px: 0.75 }}
                    >
                      K线
                    </Button>
                  </Box>
                );
              })}
            </Box>
          ))}
        </Stack>
      </Box>
    </Box>
  );
}

export default SignalAlertPanel;
