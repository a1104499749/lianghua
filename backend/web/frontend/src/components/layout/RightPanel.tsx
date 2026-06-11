/**
 * RightPanel - Lightweight side panel (320px) with two horizontal action buttons.
 *
 * Per UI布局.md §6, the right panel contains exactly two functions
 * displayed as horizontal side-by-side buttons:
 *   1. 快捷操作 (Quick Actions) - one-click data fetch
 *   2. 用户笔记 (User Notes) - note management
 *
 * Clicking a button toggles its corresponding content panel below.
 */

import { useState } from 'react';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import Collapse from '@mui/material/Collapse';
import IconButton from '@mui/material/IconButton';
import Typography from '@mui/material/Typography';
import DownloadIcon from '@mui/icons-material/Download';
import EditNoteIcon from '@mui/icons-material/EditNote';
import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import { LAYOUT, COLORS } from '@/config/constants';
import DataFetchPanel from './DataFetchPanel';
import NotesPanel from './NotesPanel';

type PanelKey = 'fetch' | 'notes' | null;

export default function RightPanel() {
  const [activePanel, setActivePanel] = useState<PanelKey>(null);
  const [collapsed, setCollapsed] = useState(false);

  const togglePanel = (key: PanelKey) => {
    setActivePanel((prev) => (prev === key ? null : key));
  };

  return (
    <Box
      component="aside"
      sx={{
        width: collapsed ? 32 : LAYOUT.rightPanelWidth,
        minWidth: collapsed ? 32 : LAYOUT.rightPanelWidth,
        bgcolor: 'background.paper',
        borderLeft: `1px solid ${COLORS.borderColor}`,
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
        flexShrink: 0,
        transition: 'width 0.2s ease, min-width 0.2s ease',
      }}
    >
      {/* Panel header */}
      <Box
        sx={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          px: collapsed ? 0.5 : 1.5,
          py: 0.75,
          borderBottom: `1px solid ${COLORS.borderColor}`,
          minHeight: 36,
        }}
      >
        {!collapsed && (
          <Typography sx={{ fontSize: 13, fontWeight: 600, color: COLORS.textPrimary }}>
            分析面板
          </Typography>
        )}
        <IconButton
          size="small"
          onClick={() => setCollapsed((v) => !v)}
          sx={{
            color: COLORS.textSecondary,
            transform: collapsed ? 'rotate(180deg)' : 'none',
            transition: 'transform 0.2s',
          }}
        >
          <ChevronRightIcon fontSize="small" />
        </IconButton>
      </Box>

      {/* Collapsed state: show vertical icon strip */}
      {collapsed ? (
        <Box sx={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 1, pt: 1 }}>
          <IconButton size="small" onClick={() => { setCollapsed(false); setActivePanel('fetch'); }} sx={{ color: COLORS.textSecondary }}>
            <DownloadIcon fontSize="small" />
          </IconButton>
          <IconButton size="small" onClick={() => { setCollapsed(false); setActivePanel('notes'); }} sx={{ color: COLORS.textSecondary }}>
            <EditNoteIcon fontSize="small" />
          </IconButton>
        </Box>
      ) : (
        <>
          {/* Two horizontal buttons */}
          <Box sx={{ display: 'flex', gap: 1, p: 1.5 }}>
            <Button
              variant={activePanel === 'fetch' ? 'contained' : 'outlined'}
              size="small"
              startIcon={<DownloadIcon sx={{ fontSize: 16 }} />}
              onClick={() => togglePanel('fetch')}
              sx={{
                flex: 1,
                fontSize: 12,
                textTransform: 'none',
                py: 0.75,
                borderColor: activePanel === 'fetch' ? 'primary.main' : COLORS.borderColor,
                ...(activePanel === 'fetch'
                  ? { bgcolor: `${COLORS.accentPrimary}20`, color: COLORS.accentPrimary }
                  : { color: COLORS.textSecondary, '&:hover': { borderColor: COLORS.accentPrimary, bgcolor: `${COLORS.accentPrimary}08` } }),
              }}
            >
              快捷操作
            </Button>
            <Button
              variant={activePanel === 'notes' ? 'contained' : 'outlined'}
              size="small"
              startIcon={<EditNoteIcon sx={{ fontSize: 16 }} />}
              onClick={() => togglePanel('notes')}
              sx={{
                flex: 1,
                fontSize: 12,
                textTransform: 'none',
                py: 0.75,
                borderColor: activePanel === 'notes' ? 'primary.main' : COLORS.borderColor,
                ...(activePanel === 'notes'
                  ? { bgcolor: `${COLORS.accentPrimary}20`, color: COLORS.accentPrimary }
                  : { color: COLORS.textSecondary, '&:hover': { borderColor: COLORS.accentPrimary, bgcolor: `${COLORS.accentPrimary}08` } }),
              }}
            >
              用户笔记
            </Button>
          </Box>

          {/* Panel content area */}
          <Box sx={{ flex: 1, overflow: 'auto' }}>
            <Collapse in={activePanel === 'fetch'} timeout={200}>
              {activePanel === 'fetch' && (
                <Box sx={{ px: 1.5, pb: 1.5 }}>
                  <DataFetchPanel />
                </Box>
              )}
            </Collapse>
            <Collapse in={activePanel === 'notes'} timeout={200}>
              {activePanel === 'notes' && (
                <Box sx={{ px: 1.5, pb: 1.5, height: '100%' }}>
                  <NotesPanel />
                </Box>
              )}
            </Collapse>

            {/* Empty state when no panel is active */}
            {activePanel === null && (
              <Box
                sx={{
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  height: '100%',
                  gap: 1,
                  color: COLORS.textMuted,
                }}
              >
                <Typography sx={{ fontSize: 12 }}>点击上方按钮展开功能面板</Typography>
              </Box>
            )}
          </Box>
        </>
      )}
    </Box>
  );
}
