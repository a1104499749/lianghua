/**
 * GlobalTaskProgress — App-wide progress indicator.
 *
 * Sits between the main content and the StatusBar. Reads from the global
 * useAppStore (populated by WebSocket progress broadcasts from the backend).
 *
 * Shows progress for ANY running task: data fetching, backtesting,
 * strategy analysis, etc. Auto-hides when no task is running.
 */

import Box from '@mui/material/Box';
import LinearProgress from '@mui/material/LinearProgress';
import Typography from '@mui/material/Typography';
import IconButton from '@mui/material/IconButton';
import CloseIcon from '@mui/icons-material/Close';
import { COLORS } from '@/config/constants';
import { useAppStore } from '@/stores/useAppStore';

export default function GlobalTaskProgress() {
  const progressVisible = useAppStore((s) => s.progressVisible);
  const progressPercent = useAppStore((s) => s.progressPercent);
  const progressMessage = useAppStore((s) => s.progressMessage);
  const progressTaskId = useAppStore((s) => s.progressTaskId);
  const hideProgress = useAppStore((s) => s.hideProgress);

  if (!progressVisible) return null;

  // Determine task label for display
  const taskLabels: Record<string, string> = {
    data_fetch: '数据拉取',
    fetch_single: '个股拉取',
    backtest_all: '回测分析',
    manual: '处理中',
  };
  const taskLabel = taskLabels[progressTaskId] || '处理中';

  return (
    <Box
      sx={{
        display: 'flex',
        alignItems: 'center',
        gap: 1,
        px: 2,
        py: 0.5,
        bgcolor: `${COLORS.accentPrimary}08`,
        borderTop: `1px solid ${COLORS.borderColor}`,
        minHeight: 28,
      }}
    >
      {/* Task type badge */}
      <Typography
        sx={{
          fontSize: 10,
          fontWeight: 600,
          color: COLORS.accentPrimary,
          bgcolor: `${COLORS.accentPrimary}15`,
          px: 0.75,
          py: 0.15,
          borderRadius: 0.5,
          whiteSpace: 'nowrap',
        }}
      >
        {taskLabel}
      </Typography>

      {/* Progress bar */}
      <Box sx={{ flex: 1 }}>
        <LinearProgress
          variant={progressPercent > 0 ? 'determinate' : 'indeterminate'}
          value={progressPercent}
          sx={{
            height: 3,
            borderRadius: 1.5,
            bgcolor: COLORS.bgCard,
            '& .MuiLinearProgress-bar': {
              bgcolor: COLORS.accentPrimary,
              borderRadius: 1.5,
            },
          }}
        />
      </Box>

      {/* Message */}
      <Typography
        sx={{
          fontSize: 10,
          color: COLORS.textSecondary,
          maxWidth: 300,
          overflow: 'hidden',
          textOverflow: 'ellipsis',
          whiteSpace: 'nowrap',
        }}
      >
        {progressMessage}
      </Typography>

      {/* Percentage */}
      {progressPercent > 0 && (
        <Typography
          sx={{
            fontSize: 10,
            fontWeight: 600,
            fontFamily: "'JetBrains Mono', monospace",
            color: COLORS.textSecondary,
            minWidth: 30,
            textAlign: 'right',
          }}
        >
          {progressPercent}%
        </Typography>
      )}

      {/* Dismiss button */}
      <IconButton
        size="small"
        onClick={hideProgress}
        sx={{ p: 0.25, color: COLORS.textMuted, '&:hover': { color: COLORS.textPrimary } }}
      >
        <CloseIcon sx={{ fontSize: 12 }} />
      </IconButton>
    </Box>
  );
}
