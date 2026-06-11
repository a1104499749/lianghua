/**
 * Header - Top navigation bar (56px).
 * Shows brand name, WebSocket status indicator, and current time.
 * Also renders global WebSocket progress bar below the header.
 */

import { useState, useEffect } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Chip from '@mui/material/Chip';
import Button from '@mui/material/Button';
import { LAYOUT, COLORS } from '@/config/constants';
import { useAppStore } from '@/stores/useAppStore';
import { useWebSocket } from '@/hooks/useWebSocket';
import WebSocketProgress from '@/features/kline/components/WebSocketProgress';

/** Resolve dot color and label for each WS status */
const WS_STATUS_CONFIG: Record<
  'connected' | 'disconnected' | 'connecting',
  { color: string; label: string; dotColor: string }
> = {
  connected: { color: '#3fb950', label: '已连接', dotColor: '#3fb950' },
  connecting: { color: '#d29922', label: '连接中...', dotColor: '#d29922' },
  disconnected: { color: '#f85149', label: '已断开', dotColor: '#f85149' },
};

export default function Header() {
  const [currentTime, setCurrentTime] = useState(
    new Date().toLocaleString('zh-CN', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    }),
  );

  // Initialize WebSocket connection
  useWebSocket({ autoConnect: true });

  const wsStatus = useAppStore((s) => s.wsStatus);
  const progressVisible = useAppStore((s) => s.progressVisible);

  useEffect(() => {
    const timer = setInterval(() => {
      setCurrentTime(
        new Date().toLocaleString('zh-CN', {
          year: 'numeric',
          month: '2-digit',
          day: '2-digit',
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
        }),
      );
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  const statusConfig = WS_STATUS_CONFIG[wsStatus];

  return (
    <>
      <Box
        component="header"
        sx={{
          height: LAYOUT.headerHeight,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          px: 2.5,
          bgcolor: 'background.paper',
          borderBottom: `1px solid ${COLORS.borderColor}`,
          flexShrink: 0,
          position: 'relative',
          zIndex: 1100,
        }}
      >
        {/* Brand */}
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.25 }}>
          <Typography sx={{ fontSize: 24 }}>
            {'📊'}
          </Typography>
          <Typography
            variant="h6"
            sx={{
              fontWeight: 600,
              background: `linear-gradient(135deg, ${COLORS.accentPrimary}, ${COLORS.accentSecondary})`,
              WebkitBackgroundClip: 'text',
              WebkitTextFillColor: 'transparent',
              fontSize: '1.125rem',
            }}
          >
            Lianghua 量化分析平台
          </Typography>
        </Box>

        {/* Right section: WS status + time */}
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5 }}>
          {/* Vanilla JS switch */}
          <Button
            variant="outlined"
            size="small"
            href="/vanilla"
            sx={{
              textTransform: 'none',
              fontSize: 10,
              py: 0.25,
              px: 1,
              minWidth: 'auto',
              borderColor: COLORS.borderColor,
              color: COLORS.textMuted,
              '&:hover': {
                borderColor: COLORS.accentPrimary,
                color: COLORS.textPrimary,
              },
            }}
          >
            经典版
          </Button>
          {/* WebSocket connection status indicator */}
          <Chip
            label={statusConfig.label}
            size="small"
            sx={{
              height: 24,
              fontSize: 12,
              fontWeight: 500,
              bgcolor: 'transparent',
              border: `1px solid ${statusConfig.dotColor}`,
              color: statusConfig.color,
              '& .MuiChip-icon': {
                color: statusConfig.dotColor,
                fontSize: 10,
              },
            }}
            icon={
              <Box
                component="span"
                sx={{
                  width: 8,
                  height: 8,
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
          <Typography
            variant="body2"
            sx={{
              color: COLORS.textSecondary,
              fontVariantNumeric: 'tabular-nums',
              fontSize: 13,
            }}
          >
            {currentTime}
          </Typography>
        </Box>
      </Box>

      {/* Global WebSocket progress bar rendered below the header */}
      {progressVisible && <WebSocketProgress />}
    </>
  );
}
