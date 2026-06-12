/**
 * TaskProgressBar — Reusable inline progress bar component.
 *
 * Reads progress from the global useAppStore (WebSocket-driven) or from
 * a specific task ID. Can also be used in controlled mode with external
 * progress values.
 *
 * Usage examples:
 *   <TaskProgressBar />                           // global progress
 *   <TaskProgressBar taskId="data_fetch" />       // filter by task
 *   <TaskProgressBar value={42} message="..." />  // controlled mode
 */

import Box from '@mui/material/Box';
import LinearProgress from '@mui/material/LinearProgress';
import Typography from '@mui/material/Typography';
import { COLORS } from '@/config/constants';
import { useTaskProgress } from '@/hooks/useTaskProgress';

interface TaskProgressBarProps {
  /** Filter progress events by task ID (optional) */
  taskId?: string;
  /** Controlled mode: external progress value (0-100) */
  value?: number;
  /** Controlled mode: external message */
  message?: string;
  /** Controlled mode: whether the bar is visible */
  visible?: boolean;
  /** Bar height in pixels (default: 4) */
  height?: number;
  /** Whether to show the percentage text (default: true) */
  showPercent?: boolean;
  /** Whether to auto-hide when complete (default: true) */
  autoHide?: boolean;
  /** Callback when task completes */
  onComplete?: () => void;
  /** Callback on error */
  onError?: (msg: string) => void;
}

export default function TaskProgressBar({
  taskId,
  value: externalValue,
  message: externalMessage,
  visible: externalVisible,
  height = 4,
  showPercent = true,
  autoHide = true,
  onComplete,
  onError,
}: TaskProgressBarProps) {
  const taskProgress = useTaskProgress({
    taskId,
    onComplete,
    onError,
  });

  // Determine mode: controlled (external props) vs. store-driven
  const isControlled = externalValue !== undefined;
  const percent = isControlled ? externalValue : taskProgress.percent;
  const message = isControlled ? (externalMessage ?? '') : taskProgress.message;
  const isVisible = isControlled
    ? (externalVisible ?? true)
    : (taskProgress.isRunning || (!autoHide && taskProgress.percent > 0));

  if (!isVisible) return null;

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
      <LinearProgress
        variant={percent > 0 ? 'determinate' : 'indeterminate'}
        value={percent}
        sx={{
          height,
          borderRadius: height / 2,
          bgcolor: COLORS.bgCard,
          '& .MuiLinearProgress-bar': {
            bgcolor: COLORS.accentPrimary,
            borderRadius: height / 2,
          },
        }}
      />
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography
          sx={{
            fontSize: 10,
            color: COLORS.textMuted,
            overflow: 'hidden',
            textOverflow: 'ellipsis',
            whiteSpace: 'nowrap',
            flex: 1,
          }}
        >
          {message}
        </Typography>
        {showPercent && percent > 0 && (
          <Typography
            sx={{
              fontSize: 10,
              color: COLORS.textSecondary,
              fontWeight: 600,
              fontFamily: "'JetBrains Mono', monospace",
              ml: 1,
            }}
          >
            {percent}%
          </Typography>
        )}
      </Box>
    </Box>
  );
}
