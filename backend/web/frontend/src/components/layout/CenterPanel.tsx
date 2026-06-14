/**
 * CenterPanel - Main content area.
 * Structure: (FactorSummaryPanel | KLineView) + Feature content area.
 *
 * v1.1 布局重构（对齐 因子系统-消费端UI设计规范.md §1.1）：
 * - 因子展示面板移至 K线图左侧（280px），与K线图并排
 * - K线图下方的 Tab 区保留：信号/预警/评测/因子/交易 五个 Tab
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
import FactorSummaryPanel from '@/features/event/components/FactorSummaryPanel';

const FACTOR_PANEL_WIDTH = 280;

export default function CenterPanel() {
  const [klineExpanded, setKlineExpanded] = useState(true);
  const [factorPanelVisible, setFactorPanelVisible] = useState(true);

  const toggleKline = useCallback(() => {
    setKlineExpanded((v) => !v);
  }, []);

  const toggleFactorPanel = useCallback(() => {
    setFactorPanelVisible((v) => !v);
  }, []);

  return (
    <Box
      component="main"
      sx={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        bgcolor: 'background.default',
        minWidth: 0,
      }}
    >
      {/* K-line chart area — content-driven height, grows with sub-charts */}
      {klineExpanded && (
        <Box
          sx={{
            flexShrink: 0,
            display: 'flex',
            flexDirection: 'row',
            borderBottom: `1px solid ${COLORS.borderColor}`,
            minHeight: 600,
          }}
        >
          {/* 因子展示面板（左侧，280px 可折叠） */}
          {factorPanelVisible && <FactorSummaryPanel width={FACTOR_PANEL_WIDTH} />}

          {/* K线主图区 */}
          <Box
            sx={{
              flex: 1,
              minWidth: 0,
              display: 'flex',
              flexDirection: 'column',
            }}
          >
            <KLineView />
          </Box>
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
        {klineExpanded && (
          <IconButton
            size="small"
            onClick={(e) => {
              e.stopPropagation();
              toggleFactorPanel();
            }}
            sx={{ ml: 2, color: COLORS.textMuted, p: 0.25 }}
            title={factorPanelVisible ? '隐藏因子面板' : '显示因子面板'}
          >
            <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
              {factorPanelVisible ? '◀' : '▶'} 因子
            </Typography>
          </IconButton>
        )}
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
