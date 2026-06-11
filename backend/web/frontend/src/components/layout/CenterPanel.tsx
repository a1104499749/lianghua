/**
 * CenterPanel - Main content area.
 * Structure: K-line chart area (collapsible) + Feature content area (dynamic module panels).
 *
 * K-line chart is always rendered at the top; users can collapse/expand it
 * via a toggle to give more space to the feature content below.
 * Both sections use flex proportions with no fixed heights.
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

/** Default flex ratio: K-line takes ~60%, feature content ~40% */
const KLINE_FLEX = 3;
const FEATURE_FLEX = 2;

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
        overflow: 'hidden',
      }}
    >
      {/* K-line chart area - flex:3, auto-scaling, no fixed height */}
      {klineExpanded && (
        <Box
          sx={{
            flex: KLINE_FLEX,
            display: 'flex',
            flexDirection: 'column',
            overflow: 'hidden',
            minHeight: 0,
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

      {/* Feature content area - flex:2, scrollable */}
      <Box
        sx={{
          flex: klineExpanded ? FEATURE_FLEX : 1,
          display: 'flex',
          flexDirection: 'column',
          overflow: 'auto',
          minHeight: 0,
        }}
      >
        <FeatureContent />
      </Box>
    </Box>
  );
}
