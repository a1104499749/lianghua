/**
 * TradeMarkers - Trade annotation management panel and lightweight-charts
 * marker conversion utilities.
 *
 * Includes a UI panel for viewing/adding/removing trade markers and a
 * pure utility function to convert TradeMarker[] to lightweight-charts format.
 */

import React, { useState, useCallback } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import List from '@mui/material/List';
import ListItem from '@mui/material/ListItem';
import ListItemText from '@mui/material/ListItemText';
import IconButton from '@mui/material/IconButton';
import Button from '@mui/material/Button';
import ToggleButton from '@mui/material/ToggleButton';
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup';
import Dialog from '@mui/material/Dialog';
import DialogTitle from '@mui/material/DialogTitle';
import DialogContent from '@mui/material/DialogContent';
import DialogActions from '@mui/material/DialogActions';
import TextField from '@mui/material/TextField';
import Tooltip from '@mui/material/Tooltip';
import AddIcon from '@mui/icons-material/Add';
import DeleteIcon from '@mui/icons-material/Delete';
import ArrowUpwardIcon from '@mui/icons-material/ArrowUpward';
import ArrowDownwardIcon from '@mui/icons-material/ArrowDownward';
import { COLORS } from '@/config/constants';
import type { ChartTypeVariant } from '@/types/common';
import type { TradeMarker } from '@/types/kline';

/** Lightweight-charts compatible marker format (LWC v5) */
export interface LWCMarker {
  time: string;
  position: 'aboveBar' | 'belowBar' | 'inBar';
  color: string;
  shape: 'arrowUp' | 'arrowDown' | 'circle' | 'square';
  text: string;
}

/**
 * Convert internal TradeMarker[] to lightweight-charts marker format.
 * Pure utility function — does not depend on React.
 *
 * @param markers - Array of internal trade markers
 * @returns Array of lightweight-charts compatible markers
 */
export function toLightweightMarkers(markers: TradeMarker[]): LWCMarker[] {
  return markers.map((m) => ({
    time: m.time_key,
    position: m.position,
    color: m.color,
    shape: m.shape,
    text: m.text,
  }));
}

interface TradeMarkersProps {
  /** Current trade markers */
  markers: TradeMarker[];
  /** Callback when markers array changes */
  onMarkersChange: (markers: TradeMarker[]) => void;
  /** Callback to add a new marker */
  onAddMarker: (marker: Omit<TradeMarker, 'time_key'>) => void;
  /** Callback to remove a marker by index */
  onRemoveMarker: (index: number) => void;
  /** Current chart type (informational) */
  chartType: ChartTypeVariant;
}

/** Direction type for new marker */
type MarkerDirection = 'buy' | 'sell';

interface NewMarkerForm {
  time: string;
  direction: MarkerDirection;
  text: string;
}

const DEFAULT_FORM: NewMarkerForm = {
  time: '',
  direction: 'buy',
  text: '',
};

const TradeMarkers: React.FC<TradeMarkersProps> = ({
  markers,
  onMarkersChange,
  onAddMarker,
  onRemoveMarker,
}) => {
  const [dialogOpen, setDialogOpen] = useState<boolean>(false);
  const [form, setForm] = useState<NewMarkerForm>(DEFAULT_FORM);

  const handleOpenDialog = useCallback((): void => {
    setForm(DEFAULT_FORM);
    setDialogOpen(true);
  }, []);

  const handleCloseDialog = useCallback((): void => {
    setDialogOpen(false);
  }, []);

  const handleFormChange = useCallback(
    (field: keyof NewMarkerForm, value: string): void => {
      setForm((prev) => ({ ...prev, [field]: value }));
    },
    [],
  );

  const handleDirectionChange = useCallback(
    (_event: React.MouseEvent<HTMLElement>, newDir: MarkerDirection | null): void => {
      if (newDir !== null) {
        setForm((prev) => ({ ...prev, direction: newDir }));
      }
    },
    [],
  );

  const handleAddMarker = useCallback((): void => {
    if (!form.time.trim()) return;

    const newMarker: Omit<TradeMarker, 'time_key'> = {
      position: form.direction === 'buy' ? 'belowBar' : 'aboveBar',
      color: form.direction === 'buy' ? COLORS.colorUp : COLORS.colorDown,
      shape: form.direction === 'buy' ? 'arrowUp' : 'arrowDown',
      text: form.text || (form.direction === 'buy' ? '买入' : '卖出'),
    };

    onAddMarker(newMarker);

    // Also update the full marker with time for direct array management
    const fullMarker: TradeMarker = {
      time_key: form.time,
      ...newMarker,
    };
    onMarkersChange([...markers, fullMarker]);

    setDialogOpen(false);
  }, [form, markers, onAddMarker, onMarkersChange]);

  const handleRemoveMarker = useCallback(
    (index: number): void => {
      onRemoveMarker(index);
    },
    [onRemoveMarker],
  );

  return (
    <Box
      sx={{
        display: 'flex',
        flexDirection: 'column',
        gap: 1,
      }}
    >
      {/* Header */}
      <Box
        sx={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
        }}
      >
        <Typography
          variant="caption"
          sx={{
            fontSize: 11,
            fontWeight: 600,
            color: COLORS.textMuted,
            textTransform: 'uppercase',
            letterSpacing: '0.05em',
          }}
        >
          交易标记 ({markers.length})
        </Typography>

        <Tooltip title="添加交易标记">
          <IconButton
            size="small"
            onClick={handleOpenDialog}
            sx={{
              color: COLORS.textMuted,
              p: 0.25,
              '&:hover': { color: COLORS.accentPrimary },
            }}
          >
            <AddIcon sx={{ fontSize: 16 }} />
          </IconButton>
        </Tooltip>
      </Box>

      {/* Marker list */}
      {markers.length === 0 ? (
        <Typography
          sx={{ fontSize: 11, color: COLORS.textMuted, fontStyle: 'italic', py: 0.5 }}
        >
          暂无交易标记
        </Typography>
      ) : (
        <List dense disablePadding sx={{ maxHeight: 200, overflow: 'auto' }}>
          {markers.map((marker, index) => {
            const isBuy: boolean = marker.shape === 'arrowUp';
            return (
              <ListItem
                key={`${marker.time_key}-${index}`}
                disablePadding
                secondaryAction={
                  <IconButton
                    edge="end"
                    size="small"
                    onClick={() => handleRemoveMarker(index)}
                    sx={{ color: COLORS.textMuted, p: 0.25 }}
                  >
                    <DeleteIcon sx={{ fontSize: 14 }} />
                  </IconButton>
                }
                sx={{
                  py: 0.3,
                  px: 0.5,
                  borderRadius: '4px',
                  '&:hover': { bgcolor: `${COLORS.bgCard}80` },
                }}
              >
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, width: '100%' }}>
                  {isBuy ? (
                    <ArrowUpwardIcon sx={{ fontSize: 14, color: COLORS.colorUp }} />
                  ) : (
                    <ArrowDownwardIcon sx={{ fontSize: 14, color: COLORS.colorDown }} />
                  )}
                  <ListItemText
                    primary={marker.text}
                    secondary={marker.time_key}
                    primaryTypographyProps={{
                      sx: {
                        fontSize: 11,
                        color: isBuy ? COLORS.colorUp : COLORS.colorDown,
                        fontWeight: 600,
                        lineHeight: 1.2,
                      },
                    }}
                    secondaryTypographyProps={{
                      sx: {
                        fontSize: 10,
                        color: COLORS.textMuted,
                        fontFamily: "'JetBrains Mono', 'Fira Code', monospace",
                        lineHeight: 1.2,
                      },
                    }}
                  />
                </Box>
              </ListItem>
            );
          })}
        </List>
      )}

      {/* Add marker dialog */}
      <Dialog
        open={dialogOpen}
        onClose={handleCloseDialog}
        maxWidth="xs"
        fullWidth
        PaperProps={{
          sx: {
            bgcolor: COLORS.bgSecondary,
            borderRadius: '8px',
            border: `1px solid ${COLORS.borderColor}`,
          },
        }}
      >
        <DialogTitle
          sx={{
            fontSize: 14,
            fontWeight: 600,
            color: COLORS.textPrimary,
            pb: 1,
          }}
        >
          添加交易标记
        </DialogTitle>
        <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
          {/* Time input */}
          <TextField
            label="时间"
            placeholder="YYYY-MM-DD"
            value={form.time}
            onChange={(e) => handleFormChange('time', e.target.value)}
            size="small"
            fullWidth
            InputLabelProps={{ shrink: true }}
            sx={{
              '& .MuiOutlinedInput-root': {
                fontSize: 12,
                color: COLORS.textPrimary,
                '& fieldset': { borderColor: COLORS.borderColor },
              },
              '& .MuiInputLabel-root': {
                fontSize: 12,
                color: COLORS.textMuted,
              },
            }}
          />

          {/* Direction toggle */}
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5 }}>
            <Typography sx={{ fontSize: 12, color: COLORS.textMuted }}>
              方向:
            </Typography>
            <ToggleButtonGroup
              value={form.direction}
              exclusive
              onChange={handleDirectionChange}
              size="small"
            >
              <ToggleButton
                value="buy"
                sx={{
                  px: 1.5,
                  py: 0.4,
                  fontSize: 11,
                  fontWeight: 600,
                  color: form.direction === 'buy' ? COLORS.colorUp : COLORS.textMuted,
                  border: `1px solid ${COLORS.borderColor}`,
                  borderRadius: '4px !important',
                  textTransform: 'none',
                  '&.Mui-selected': {
                    color: COLORS.colorUp,
                    backgroundColor: `${COLORS.colorUp}20`,
                    borderColor: COLORS.colorUp,
                  },
                }}
              >
                <ArrowUpwardIcon sx={{ fontSize: 14, mr: 0.5 }} />
                买入
              </ToggleButton>
              <ToggleButton
                value="sell"
                sx={{
                  px: 1.5,
                  py: 0.4,
                  fontSize: 11,
                  fontWeight: 600,
                  color: form.direction === 'sell' ? COLORS.colorDown : COLORS.textMuted,
                  border: `1px solid ${COLORS.borderColor}`,
                  borderRadius: '4px !important',
                  textTransform: 'none',
                  ml: 0.5,
                  '&.Mui-selected': {
                    color: COLORS.colorDown,
                    backgroundColor: `${COLORS.colorDown}20`,
                    borderColor: COLORS.colorDown,
                  },
                }}
              >
                <ArrowDownwardIcon sx={{ fontSize: 14, mr: 0.5 }} />
                卖出
              </ToggleButton>
            </ToggleButtonGroup>
          </Box>

          {/* Text input */}
          <TextField
            label="备注"
            placeholder="交易备注（可选）"
            value={form.text}
            onChange={(e) => handleFormChange('text', e.target.value)}
            size="small"
            fullWidth
            InputLabelProps={{ shrink: true }}
            sx={{
              '& .MuiOutlinedInput-root': {
                fontSize: 12,
                color: COLORS.textPrimary,
                '& fieldset': { borderColor: COLORS.borderColor },
              },
              '& .MuiInputLabel-root': {
                fontSize: 12,
                color: COLORS.textMuted,
              },
            }}
          />
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2 }}>
          <Button
            onClick={handleCloseDialog}
            size="small"
            sx={{
              fontSize: 11,
              color: COLORS.textMuted,
              textTransform: 'none',
            }}
          >
            取消
          </Button>
          <Button
            onClick={handleAddMarker}
            variant="contained"
            size="small"
            disabled={!form.time.trim()}
            sx={{
              fontSize: 11,
              textTransform: 'none',
              bgcolor: COLORS.accentPrimary,
              '&:hover': { bgcolor: '#2563eb' },
            }}
          >
            添加
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};

export default TradeMarkers;
