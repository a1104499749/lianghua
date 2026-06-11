/**
 * StatusBar - Bottom status bar (28px).
 * Shows current stock, period, WebSocket connection status, and version info.
 */

import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Chip from '@mui/material/Chip';
import { LAYOUT, COLORS } from '@/config/constants';
import { useStockStore } from '@/stores/useStockStore';
import { useAppStore } from '@/stores/useAppStore';

/** Resolve dot color and label for each WS status */
const WS_STATUS_CONFIG: Record<
  'connected' | 'disconnected' | 'connecting',
  { color: string; label: string; dotColor: string }
> = {
  connected: { color: '#3fb950', label: '已连接', dotColor: '#3fb950' },
  connecting: { color: '#d29922', label: '连接中...', dotColor: '#d29922' },
  disconnected: { color: '#f85149', label: '已断开', dotColor: '#f85149' },
};

export default function StatusBar() {
  const { currentStock, currentPeriod } = useStockStore();
  const wsStatus = useAppStore((s) => s.wsStatus);

  const statusConfig = WS_STATUS_CONFIG[wsStatus];

  return (
    <Box
      component="footer"
      sx={{
        height: LAYOUT.statusBarHeight,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        px: 2,
        bgcolor: 'background.paper',
        borderTop: `1px solid ${COLORS.borderColor}`,
        flexShrink: 0,
      }}
    >
      <Typography variant="caption" color="text.secondary" sx={{ fontSize: 11 }}>
        {currentStock} | {currentPeriod}
      </Typography>

      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
        {/* WebSocket connection status indicator */}
        <Chip
          label={statusConfig.label}
          size="small"
          sx={{
            height: 18,
            fontSize: 10,
            fontWeight: 500,
            bgcolor: 'transparent',
            border: `1px solid ${statusConfig.dotColor}`,
            color: statusConfig.color,
            '& .MuiChip-icon': {
              color: statusConfig.dotColor,
              fontSize: 8,
            },
          }}
          icon={
            <Box
              component="span"
              sx={{
                width: 6,
                height: 6,
                borderRadius: '50%',
                bgcolor: statusConfig.dotColor,
                display: 'inline-block',
                animation:
                  wsStatus === 'connecting'
                    ? 'pulse 1.5s ease-in-out infinite'
                    : 'none',
                '@keyframes pulse': {
                  '0%, 100%': { opacity: 1 },
                  '50%': { opacity: 0.4 },
                },
              }}
            />
          }
        />

        <Typography variant="caption" color="text.secondary" sx={{ fontSize: 11 }}>
          Lianghua v2.0
        </Typography>
      </Box>
    </Box>
  );
}
