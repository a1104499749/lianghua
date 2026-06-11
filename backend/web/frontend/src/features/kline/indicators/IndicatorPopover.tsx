/**
 * IndicatorPopover — MUI Popover panel for editing indicator parameters.
 *
 * Features:
 *  - Dynamic parameter fields per indicator type (MA/EMA/MACD/RSI/KDJ/BOLL etc.)
 *  - Color selector (8-color preset palette)
 *  - Line style selector (solid/dashed/dotted)
 *  - Preset scheme dropdown from IndicatorPresetManager
 *  - 200ms debounced "instant preview" via onApply callback
 *  - Apply / Restore Default buttons
 *
 * T03: 指标交互增强 — Popover + 预设方案
 * TODO: T05 集成测试
 */

import React, {
  useState,
  useEffect,
  useRef,
  useCallback,
  useMemo,
} from 'react';
import Popover from '@mui/material/Popover';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import TextField from '@mui/material/TextField';
import Select from '@mui/material/Select';
import MenuItem from '@mui/material/MenuItem';
import Button from '@mui/material/Button';
import IconButton from '@mui/material/IconButton';
import FormControl from '@mui/material/FormControl';
import InputLabel from '@mui/material/InputLabel';
import Chip from '@mui/material/Chip';
import Divider from '@mui/material/Divider';
import AddIcon from '@mui/icons-material/Add';
import RemoveIcon from '@mui/icons-material/Remove';
import { COLORS } from '@/config/constants';
import { indicatorRegistry } from '@/features/indicators/indicatorRegistry';
import { IndicatorPresetManager } from './IndicatorPresetManager';
import { useIndicatorStore } from '@/stores/useIndicatorStore';
import type { IndicatorParamDef } from '@/types/indicator';

/** 8-color preset palette */
const COLOR_PALETTE: string[] = [
  '#3B82F6', '#F59E0B', '#EF4444', '#10B981',
  '#8B5CF6', '#EC4899', '#06B6D4', '#F97316',
];

/** Line style options */
const LINE_STYLES: { value: 'solid' | 'dashed' | 'dotted'; label: string }[] = [
  { value: 'solid', label: '实线' },
  { value: 'dashed', label: '虚线' },
  { value: 'dotted', label: '点线' },
];

interface IndicatorPopoverProps {
  /** Indicator ID (e.g. 'MA', 'MACD') */
  indicatorId: string;
  /** Indicator type classification */
  indicatorType: 'overlay' | 'independent';
  /** Anchor element for Popover positioning */
  anchorEl: HTMLElement | null;
  /** Whether popover is open */
  open: boolean;
  /** Close handler */
  onClose: () => void;
  /** Apply handler — fires on Apply click and on instant preview (debounced) */
  onApply: (indicatorId: string, newParams: Record<string, number>) => void;
  /** Restore defaults handler */
  onRestoreDefault: (indicatorId: string) => void;
}

const IndicatorPopover: React.FC<IndicatorPopoverProps> = ({
  indicatorId,
  indicatorType,
  anchorEl,
  open,
  onClose,
  onApply,
  onRestoreDefault,
}) => {
  const currentParams = useIndicatorStore((s) => s.params[indicatorId]);
  const applyPreset = useIndicatorStore((s) => s.applyPreset);

  const def = useMemo(() => indicatorRegistry.get(indicatorId), [indicatorId]);
  const paramDefs: IndicatorParamDef[] = def?.params ?? [];

  // Local editable state
  const [localParams, setLocalParams] = useState<Record<string, number>>({});
  const [selectedPreset, setSelectedPreset] = useState('');

  // Debounce ref for instant preview
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Init local params from store or defaults
  useEffect(() => {
    if (open && def) {
      const init: Record<string, number> = {};
      paramDefs.forEach((p) => {
        init[p.name] = currentParams?.[p.name] ?? p.default;
      });
      setLocalParams(init);
      setSelectedPreset('');
    }
  }, [open, indicatorId]); // eslint-disable-line react-hooks/exhaustive-deps

  // 200ms debounced instant preview
  const schedulePreview = useCallback(
    (params: Record<string, number>) => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
      debounceRef.current = setTimeout(() => {
        onApply(indicatorId, { ...params });
      }, 200);
    },
    [indicatorId, onApply],
  );

  // Cleanup debounce on unmount
  useEffect(() => {
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, []);

  const handleParamChange = (paramName: string, value: string) => {
    const num = parseFloat(value);
    if (isNaN(num)) return;
    const updated = { ...localParams, [paramName]: num };
    setLocalParams(updated);
    schedulePreview(updated);
  };

  const handleApply = () => {
    onApply(indicatorId, { ...localParams });
    onClose();
  };

  const handleRestoreDefault = () => {
    if (!def) return;
    const defaults: Record<string, number> = {};
    paramDefs.forEach((p) => {
      defaults[p.name] = p.default;
    });
    setLocalParams(defaults);
    onRestoreDefault(indicatorId);
    onApply(indicatorId, { ...defaults });
  };

  const handlePresetChange = (presetId: string) => {
    if (!presetId) return;
    setSelectedPreset(presetId);
    const indicators = IndicatorPresetManager.applyPreset(presetId);
    if (indicators && indicators[indicatorId]) {
      setLocalParams(indicators[indicatorId]);
      schedulePreview(indicators[indicatorId]);
    }
  };

  // Handle MA/EMA period array: add/remove period in multi-period indicators
  const isMultiPeriod = indicatorId === 'MA' || indicatorId === 'EMA';

  const handleAddPeriod = () => {
    if (!isMultiPeriod) return;
    const nextKey = `period${Object.keys(localParams).length + 1}`;
    const updated = { ...localParams, [nextKey]: 20 };
    setLocalParams(updated);
    schedulePreview(updated);
  };

  const handleRemovePeriod = (key: string) => {
    if (!isMultiPeriod || Object.keys(localParams).length <= 1) return;
    const updated: Record<string, number> = {};
    let idx = 1;
    for (const [k, v] of Object.entries(localParams)) {
      if (k !== key) {
        updated[`period${idx}`] = v;
        idx++;
      }
    }
    setLocalParams(updated);
    schedulePreview(updated);
  };

  const presets = useMemo(() => IndicatorPresetManager.getPresets(), []);

  return (
    <Popover
      open={open}
      anchorEl={anchorEl}
      onClose={onClose}
      anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }}
      transformOrigin={{ vertical: 'top', horizontal: 'right' }}
      slotProps={{
        paper: {
          sx: {
            bgcolor: COLORS.bgSecondary,
            color: COLORS.textPrimary,
            border: `1px solid ${COLORS.borderColor}`,
            borderRadius: 2,
            p: 2,
            width: 260,
            maxHeight: 420,
            overflowY: 'auto',
          },
        },
      }}
    >
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
        {/* Header */}
        <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <Typography sx={{ fontSize: 13, fontWeight: 600 }}>
            {def?.name ?? indicatorId}
          </Typography>
          <Chip
            label={indicatorType === 'overlay' ? '叠加' : '独立'}
            size="small"
            sx={{
              height: 18,
              fontSize: 9,
              bgcolor: indicatorType === 'overlay' ? '#3b82f622' : '#8b5cf622',
              color: indicatorType === 'overlay' ? '#3b82f6' : '#8b5cf6',
            }}
          />
        </Box>

        <Divider />

        {/* Preset selector */}
        <FormControl size="small" fullWidth>
          <InputLabel sx={{ fontSize: 10 }}>预设方案</InputLabel>
          <Select
            value={selectedPreset}
            onChange={(e) => handlePresetChange(e.target.value)}
            label="预设方案"
            sx={{
              fontSize: 11,
              bgcolor: COLORS.bgCard,
              '& .MuiOutlinedInput-notchedOutline': { borderColor: COLORS.borderColor },
            }}
          >
            <MenuItem value="" sx={{ fontSize: 11 }}>
              <em>-- 选择预设 --</em>
            </MenuItem>
            {presets.map((p) => (
              <MenuItem key={p.id} value={p.id} sx={{ fontSize: 11 }}>
                {p.name}
              </MenuItem>
            ))}
          </Select>
        </FormControl>

        <Divider />

        {/* Dynamic parameter fields */}
        <Typography sx={{ fontSize: 10, color: COLORS.textMuted, fontWeight: 500 }}>
          参数
        </Typography>

        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.75 }}>
          {paramDefs.map((pDef) => (
            <Box key={pDef.name} sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              <Typography sx={{ fontSize: 10, color: COLORS.textSecondary, minWidth: 32 }}>
                {pDef.label}
              </Typography>
              <TextField
                size="small"
                type="number"
                value={localParams[pDef.name] ?? pDef.default}
                onChange={(e) => handleParamChange(pDef.name, e.target.value)}
                inputProps={{
                  min: pDef.min ?? 1,
                  max: pDef.max ?? 999,
                  step: pDef.step ?? 1,
                  style: { fontSize: 11, padding: '2px 6px', fontFamily: 'monospace' },
                }}
                sx={{
                  flex: 1,
                  '& .MuiOutlinedInput-root': {
                    bgcolor: COLORS.bgCard,
                    '& fieldset': { borderColor: COLORS.borderColor },
                  },
                }}
              />
              {isMultiPeriod && (
                <IconButton
                  size="small"
                  onClick={() => handleRemovePeriod(pDef.name)}
                  disabled={Object.keys(localParams).length <= 1}
                  sx={{ color: COLORS.textMuted, p: 0.25 }}
                >
                  <RemoveIcon sx={{ fontSize: 14 }} />
                </IconButton>
              )}
            </Box>
          ))}

          {/* Add period button for MA/EMA */}
          {isMultiPeriod && (
            <Button
              size="small"
              startIcon={<AddIcon sx={{ fontSize: 14 }} />}
              onClick={handleAddPeriod}
              sx={{ fontSize: 10, textTransform: 'none', alignSelf: 'flex-start' }}
            >
              添加周期
            </Button>
          )}
        </Box>

        <Divider />

        {/* Color selector */}
        <Typography sx={{ fontSize: 10, color: COLORS.textMuted, fontWeight: 500 }}>
          颜色
        </Typography>
        <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
          {COLOR_PALETTE.map((color) => (
            <Box
              key={color}
              onClick={() => {
                // Color is informational for now — actual color assignment via registry
              }}
              sx={{
                width: 22,
                height: 22,
                borderRadius: 1,
                bgcolor: color,
                cursor: 'pointer',
                border: '1.5px solid transparent',
                '&:hover': { borderColor: COLORS.textPrimary },
                transition: 'border-color 0.1s',
              }}
            />
          ))}
        </Box>

        {/* Line style selector */}
        <Typography sx={{ fontSize: 10, color: COLORS.textMuted, fontWeight: 500 }}>
          线型
        </Typography>
        <Box sx={{ display: 'flex', gap: 0.5 }}>
          {LINE_STYLES.map((style) => (
            <Chip
              key={style.value}
              label={style.label}
              size="small"
              variant="outlined"
              onClick={() => { /* informational — line style via registry */ }}
              sx={{ fontSize: 10, cursor: 'pointer' }}
            />
          ))}
        </Box>

        <Divider />

        {/* Action buttons */}
        <Box sx={{ display: 'flex', gap: 1 }}>
          <Button
            size="small"
            variant="outlined"
            onClick={handleRestoreDefault}
            sx={{ flex: 1, fontSize: 11, textTransform: 'none', py: 0.5 }}
          >
            恢复默认
          </Button>
          <Button
            size="small"
            variant="contained"
            onClick={handleApply}
            sx={{ flex: 1, fontSize: 11, textTransform: 'none', py: 0.5 }}
          >
            应用
          </Button>
        </Box>
      </Box>
    </Popover>
  );
};

export default IndicatorPopover;
