/**
 * KLineToolbar - Chart action buttons (fullscreen, reset zoom, add overlay stock).
 * P2-1: Fullscreen toggle + reset zoom.
 * T03: Indicator gear buttons + IndicatorPopover integration.
 */

import React, { useState, useCallback, useEffect } from 'react';
import Box from '@mui/material/Box';
import IconButton from '@mui/material/IconButton';
import Tooltip from '@mui/material/Tooltip';
import Dialog from '@mui/material/Dialog';
import DialogTitle from '@mui/material/DialogTitle';
import DialogContent from '@mui/material/DialogContent';
import DialogActions from '@mui/material/DialogActions';
import TextField from '@mui/material/TextField';
import Button from '@mui/material/Button';
import FullscreenIcon from '@mui/icons-material/Fullscreen';
import FullscreenExitIcon from '@mui/icons-material/FullscreenExit';
import RestartAltIcon from '@mui/icons-material/RestartAlt';
import AddIcon from '@mui/icons-material/Add';
import SettingsIcon from '@mui/icons-material/Settings';
import { COLORS } from '@/config/constants';
import { useIndicatorStore } from '@/stores/useIndicatorStore';
import { useAppStore } from '@/stores/useAppStore';
import { useStockStore } from '@/stores/useStockStore';
import IndicatorPopover from './indicators/IndicatorPopover';

interface KLineToolbarProps {
  onAddOverlay?: (code: string) => void;
  onResetZoom?: () => void;
}

const KLineToolbar: React.FC<KLineToolbarProps> = ({ onAddOverlay, onResetZoom }) => {
  const [dialogOpen, setDialogOpen] = useState(false);
  const [stockCode, setStockCode] = useState('');

  // Fullscreen state
  const [isFullscreen, setIsFullscreen] = useState<boolean>(
    () => !!document.fullscreenElement,
  );

  // T03: Indicator popover state
  const [popoverOpen, setPopoverOpen] = useState(false);
  const [popoverAnchor, setPopoverAnchor] = useState<HTMLElement | null>(null);
  const [popoverIndicatorId, setPopoverIndicatorId] = useState<string>('');
  const [popoverIndicatorType, setPopoverIndicatorType] = useState<'overlay' | 'independent'>('overlay');

  const activeOverlay = useIndicatorStore((s) => s.activeOverlay);
  const activeIndependent = useIndicatorStore((s) => s.activeIndependent);
  const updateParams = useIndicatorStore((s) => s.updateParams);
  const resetIndicators = useIndicatorStore((s) => s.resetIndicators);
  const addToast = useAppStore((s) => s.addToast);

  useEffect(() => {
    const handleChange = (): void => {
      setIsFullscreen(!!document.fullscreenElement);
    };
    document.addEventListener('fullscreenchange', handleChange);
    return () => document.removeEventListener('fullscreenchange', handleChange);
  }, []);

  const handleToggleFullscreen = useCallback((): void => {
    if (document.fullscreenElement) {
      document.exitFullscreen().catch(console.warn);
    } else {
      document.documentElement.requestFullscreen().catch(console.warn);
    }
  }, []);

  const handleResetZoom = useCallback((): void => {
    onResetZoom?.();
  }, [onResetZoom]);

  // T03: Open indicator popover
  const handleGearClick = useCallback(
    (e: React.MouseEvent<HTMLElement>, indicatorId: string, type: 'overlay' | 'independent') => {
      setPopoverAnchor(e.currentTarget);
      setPopoverIndicatorId(indicatorId);
      setPopoverIndicatorType(type);
      setPopoverOpen(true);
    },
    [],
  );

  const handlePopoverClose = useCallback(() => {
    setPopoverOpen(false);
    setPopoverAnchor(null);
  }, []);

  // T03: Apply indicator params from popover
  const handleIndicatorApply = useCallback(
    (indicatorId: string, newParams: Record<string, number>) => {
      updateParams(indicatorId, newParams);
    },
    [updateParams],
  );

  // T03: Restore default params
  const handleIndicatorRestoreDefault = useCallback(
    (indicatorId: string) => {
      updateParams(indicatorId, {});
    },
    [updateParams],
  );

  const buttonSx = {
    width: 32,
    height: 32,
    bgcolor: COLORS.bgCard,
    border: `1px solid ${COLORS.borderColor}`,
    borderRadius: 1,
    color: COLORS.textSecondary,
    '&:hover': { bgcolor: '#292e36', color: COLORS.textPrimary },
  };

  const gearSx = {
    width: 20,
    height: 20,
    color: COLORS.textMuted,
    '&:hover': { color: COLORS.accentPrimary },
    p: 0.25,
  };

  const handleOpenDialog = useCallback((): void => {
    setStockCode('');
    setDialogOpen(true);
  }, []);

  const handleCloseDialog = useCallback((): void => {
    setDialogOpen(false);
  }, []);

  const handleSubmit = useCallback((): void => {
    const trimmed = stockCode.trim();
    if (trimmed && onAddOverlay) {
      onAddOverlay(trimmed);
    }
    setDialogOpen(false);
  }, [stockCode, onAddOverlay]);

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent): void => {
      if (e.key === 'Enter') handleSubmit();
    },
    [handleSubmit],
  );

  return (
    <>
      <Box sx={{ display: 'flex', gap: 1, alignItems: 'center' }}>
        {/* P2-1: Fullscreen toggle */}
        <Tooltip title={isFullscreen ? '退出全屏' : '全屏'} arrow>
          <IconButton size="small" sx={buttonSx} onClick={handleToggleFullscreen}>
            {isFullscreen ? <FullscreenExitIcon fontSize="small" /> : <FullscreenIcon fontSize="small" />}
          </IconButton>
        </Tooltip>

        {/* P2-1: Reset zoom */}
        <Tooltip title="重置缩放" arrow>
          <IconButton
            size="small"
            sx={{ ...buttonSx, opacity: onResetZoom ? 1 : 0.4 }}
            onClick={handleResetZoom}
            disabled={!onResetZoom}
          >
            <RestartAltIcon fontSize="small" />
          </IconButton>
        </Tooltip>

        {/* T03: Active indicator gear buttons */}
        {activeOverlay.map((id) => (
          <Tooltip key={`gear-overlay-${id}`} title={`${id} 设置`} arrow>
            <IconButton
              size="small"
              sx={gearSx}
              onClick={(e) => handleGearClick(e, id, 'overlay')}
            >
              <SettingsIcon sx={{ fontSize: 14 }} />
            </IconButton>
          </Tooltip>
        ))}
        {activeIndependent.map((id) => (
          <Tooltip key={`gear-ind-${id}`} title={`${id} 设置`} arrow>
            <IconButton
              size="small"
              sx={gearSx}
              onClick={(e) => handleGearClick(e, id, 'independent')}
            >
              <SettingsIcon sx={{ fontSize: 14 }} />
            </IconButton>
          </Tooltip>
        ))}

        <Tooltip title="添加叠加股票" arrow>
          <IconButton size="small" sx={buttonSx} onClick={handleOpenDialog}>
            <AddIcon fontSize="small" />
          </IconButton>
        </Tooltip>
      </Box>

      {/* T03: Indicator Popover */}
      <IndicatorPopover
        open={popoverOpen}
        anchorEl={popoverAnchor}
        indicatorId={popoverIndicatorId}
        indicatorType={popoverIndicatorType}
        onClose={handlePopoverClose}
        onApply={handleIndicatorApply}
        onRestoreDefault={handleIndicatorRestoreDefault}
      />

      {/* Overlay stock input dialog */}
      <Dialog
        open={dialogOpen}
        onClose={handleCloseDialog}
        maxWidth="xs"
        fullWidth
        PaperProps={{
          sx: {
            bgcolor: COLORS.bgSecondary,
            color: COLORS.textPrimary,
            border: `1px solid ${COLORS.borderColor}`,
            borderRadius: 2,
          },
        }}
      >
        <DialogTitle sx={{ fontSize: 16, fontWeight: 600 }}>添加叠加股票</DialogTitle>
        <DialogContent>
          <TextField
            autoFocus
            fullWidth
            size="small"
            label="股票代码"
            placeholder="例如: SH.600036, US.AAPL"
            value={stockCode}
            onChange={(e) => setStockCode(e.target.value)}
            onKeyDown={handleKeyDown}
            sx={{
              mt: 1,
              '& .MuiOutlinedInput-root': {
                color: COLORS.textPrimary,
                bgcolor: COLORS.bgPrimary,
                '& fieldset': { borderColor: COLORS.borderColor },
                '&:hover fieldset': { borderColor: COLORS.accentPrimary },
                '&.Mui-focused fieldset': { borderColor: COLORS.accentPrimary },
              },
              '& .MuiInputLabel-root': { color: COLORS.textSecondary, '&.Mui-focused': { color: COLORS.accentPrimary } },
            }}
          />
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2 }}>
          <Button onClick={handleCloseDialog} sx={{ color: COLORS.textSecondary, textTransform: 'none' }}>取消</Button>
          <Button
            onClick={handleSubmit}
            variant="contained"
            disabled={!stockCode.trim()}
            sx={{
              bgcolor: COLORS.accentPrimary,
              textTransform: 'none',
              '&:hover': { bgcolor: '#2563eb' },
              '&.Mui-disabled': { bgcolor: '#1e3a5f', color: COLORS.textMuted },
            }}
          >
            添加
          </Button>
        </DialogActions>
      </Dialog>
    </>
  );
};

export default KLineToolbar;
