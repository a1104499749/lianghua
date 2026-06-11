/**
 * CenterPanel - Main content area.
 * Structure: K-line chart area (collapsible) + Feature content area (dynamic module panels).
 *
 * The entire page grows with content — no fixed viewport height.
 * K-line area: content-driven height — main chart (400px) + sub-charts stack vertically.
 * Feature area: content-driven height — parameter panels stack below.
 */

import { useState, useCallback } from 'react';
import Box from '@mui/material/Box';
import IconButton from '@mui/material/IconButton';
import Typography from '@mui/material/Typography';
import ExpandLessIcon from '@mui/icons-material/ExpandLess';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import { COLORS } from '@/config/constants';
import KLineView from '@/features/kline/KLineView';
import FeatureContent from '../centerPanel/FeatureContent';

export default function CenterPanel() {
  const [klineExpanded, setKlineExpanded] = useState(true);

  const toggleKline = useCallback(() => {
    setKlineExpanded((v) => !v);
  }, []);

  return (
    <Box
      component="main"
      sx={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        bgcolor: 'background.default',
      }}
    >
      {/* K-line chart area — content-driven height, grows with sub-charts */}
      {klineExpanded && (
        <Box
          sx={{
            flexShrink: 0,
            display: 'flex',
            flexDirection: 'column',
            borderBottom: `1px solid ${COLORS.borderColor}`,
          }}
        >
          <KLineView />
        </Box>
      )}

      {/* Collapse/expand toggle bar */}
      <Box
        onClick={toggleKline}
        sx={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 0.5,
          py: 0.25,
          cursor: 'pointer',
          bgcolor: COLORS.bgSecondary,
          borderTop: `1px solid ${COLORS.borderColor}`,
          borderBottom: `1px solid ${COLORS.borderColor}`,
          '&:hover': { bgcolor: `${COLORS.accentPrimary}08` },
          transition: 'background-color 0.15s',
          flexShrink: 0,
        }}
      >
        <IconButton size="small" sx={{ color: COLORS.textMuted, p: 0 }}>
          {klineExpanded ? (
            <ExpandLessIcon sx={{ fontSize: 16 }} />
          ) : (
            <ExpandMoreIcon sx={{ fontSize: 16 }} />
          )}
        </IconButton>
        <Typography sx={{ fontSize: 10, color: COLORS.textMuted, userSelect: 'none' }}>
          {klineExpanded ? '折叠K线' : '展开K线'}
        </Typography>
      </Box>

      {/* Feature content area — content-driven, stacks below K-line */}
      <Box
        sx={{
          flexShrink: 0,
          display: 'flex',
          flexDirection: 'column',
        }}
      >
        <FeatureContent />
      </Box>
    </Box>
  );
}
