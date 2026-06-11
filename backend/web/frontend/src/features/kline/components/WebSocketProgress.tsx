/**
 * WebSocketProgress - Global WebSocket progress bar displayed at the bottom of the page.
 *
 * Reads progress state from useAppStore and renders a MUI LinearProgress bar
 * with animated slide transitions and dark theme support.
 *
 * When progressPercent is 0 or unknown, an indeterminate progress bar is shown.
 */

import Box from '@mui/material/Box';
import LinearProgress from '@mui/material/LinearProgress';
import Typography from '@mui/material/Typography';
import Slide from '@mui/material/Slide';
import { useAppStore } from '@/stores/useAppStore';
import { COLORS } from '@/config/constants';

interface WebSocketProgressProps {
  // All state is read from useAppStore; no external props needed.
}

/** Format the progress detail text, appending percentage or current/total info. */
function formatProgressMessage(
  detail: string,
  percent: number,
  taskId: string,
): string {
  if (!detail && !taskId) return '处理中...';

  const base = detail || '正在处理...';

  if (percent > 0 && percent < 100) {
    return `${base} (${percent}%)`;
  }

  return base;
}

const WebSocketProgress: React.FC<WebSocketProgressProps> = () => {
  const progressVisible = useAppStore((s) => s.progressVisible);
  const progressMessage = useAppStore((s) => s.progressMessage);
  const progressPercent = useAppStore((s) => s.progressPercent);
  const progressTaskId = useAppStore((s) => s.progressTaskId);

  // Determine bar variant: determinate when we have a meaningful percentage
  const isDeterminate = progressPercent > 0 && progressPercent <= 100;
  const variant = isDeterminate ? 'determinate' : 'indeterminate';
  const displayText = formatProgressMessage(
    progressMessage,
    progressPercent,
    progressTaskId,
  );

  return (
    <Slide direction="up" in={progressVisible} mountOnEnter unmountOnExit>
      <Box
        sx={{
          position: 'fixed',
          bottom: 0,
          left: 0,
          right: 0,
          zIndex: 2000,
          bgcolor: COLORS.bgSecondary,
          borderTop: `1px solid ${COLORS.borderColor}`,
          boxShadow: '0 -2px 12px rgba(0, 0, 0, 0.4)',
          px: 2,
          py: 0.75,
          display: 'flex',
          flexDirection: 'column',
          gap: 0.5,
        }}
      >
        {/* Progress label */}
        <Box
          sx={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}
        >
          <Typography
            sx={{
              fontSize: 12,
              color: COLORS.textPrimary,
              fontWeight: 500,
            }}
          >
            {displayText}
          </Typography>
          {isDeterminate && (
            <Typography
              sx={{
                fontSize: 11,
                color: COLORS.textMuted,
                fontFamily: 'monospace',
              }}
            >
              {progressPercent}%
            </Typography>
          )}
        </Box>

        {/* Progress bar */}
        <LinearProgress
          variant={variant}
          value={isDeterminate ? progressPercent : undefined}
          sx={{
            height: 4,
            borderRadius: 2,
            backgroundColor: COLORS.bgPrimary,
            '& .MuiLinearProgress-bar': {
              backgroundColor: COLORS.accentPrimary,
              borderRadius: 2,
            },
            '&.MuiLinearProgress-determinate .MuiLinearProgress-bar2Indeterminate': {
              backgroundColor: COLORS.accentSecondary,
            },
          }}
        />
      </Box>
    </Slide>
  );
};

export default WebSocketProgress;
