/**
 * RightPanel - Lightweight side panel (320px) with horizontal action tabs.
 *
 * Per UI布局.md §6 and 消费端UI设计规范.md §7, the right panel contains
 * three tabs:
 *   1. 快捷操作 (Quick Actions) - one-click data fetch
 *   2. 用户笔记 (User Notes) - note management
 *   3. 信号订阅 (Signal Subscription) - signal configuration (新增)
 *
 * Clicking a tab toggles its corresponding content panel below.
 */

import { useState } from 'react';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import Collapse from '@mui/material/Collapse';
import IconButton from '@mui/material/IconButton';
import Typography from '@mui/material/Typography';
import DownloadIcon from '@mui/icons-material/Download';
import EditNoteIcon from '@mui/icons-material/EditNote';
import NotificationsActiveIcon from '@mui/icons-material/NotificationsActive';
import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import { LAYOUT, COLORS } from '@/config/constants';
import DataFetchPanel from './DataFetchPanel';
import NotesPanel from './NotesPanel';
import SignalSubscriptionPanel from '@/features/event/components/SignalSubscriptionPanel';

type PanelKey = 'fetch' | 'notes' | 'signals' | null;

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
        overflow: 'auto',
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
          <IconButton size="small" onClick={() => { setCollapsed(false); setActivePanel('signals'); }} sx={{ color: COLORS.textSecondary }}>
            <NotificationsActiveIcon fontSize="small" />
          </IconButton>
        </Box>
      ) : (
        <>
          {/* Three horizontal buttons */}
          <Box sx={{ display: 'flex', gap: 0.75, p: 1.5, flexWrap: 'wrap' }}>
            <TabButton
              active={activePanel === 'fetch'}
              icon={<DownloadIcon sx={{ fontSize: 14 }} />}
              label="快捷操作"
              onClick={() => togglePanel('fetch')}
            />
            <TabButton
              active={activePanel === 'notes'}
              icon={<EditNoteIcon sx={{ fontSize: 14 }} />}
              label="用户笔记"
              onClick={() => togglePanel('notes')}
            />
            <TabButton
              active={activePanel === 'signals'}
              icon={<NotificationsActiveIcon sx={{ fontSize: 14 }} />}
              label="信号订阅"
              onClick={() => togglePanel('signals')}
            />
          </Box>

          {/* Panel content area */}
          <Box sx={{ flex: 1, overflow: 'auto', minHeight: 0 }}>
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
            <Collapse in={activePanel === 'signals'} timeout={200}>
              {activePanel === 'signals' && (
                <Box sx={{ height: '100%' }}>
                  <SignalSubscriptionPanel />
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

function TabButton({
  active,
  icon,
  label,
  onClick,
}: {
  active: boolean;
  icon: React.ReactNode;
  label: string;
  onClick: () => void;
}) {
  return (
    <Button
      variant={active ? 'contained' : 'outlined'}
      size="small"
      startIcon={icon}
      onClick={onClick}
      sx={{
        flex: '1 1 auto',
        minWidth: 0,
        fontSize: 11,
        textTransform: 'none',
        py: 0.5,
        px: 0.75,
        borderColor: active ? COLORS.accentPrimary : COLORS.borderColor,
        ...(active
          ? { bgcolor: `${COLORS.accentPrimary}20`, color: COLORS.accentPrimary }
          : { color: COLORS.textSecondary, '&:hover': { borderColor: COLORS.accentPrimary, bgcolor: `${COLORS.accentPrimary}08` } }),
      }}
    >
      {label}
    </Button>
  );
}
